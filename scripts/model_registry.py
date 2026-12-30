"""Endpoint defaults and stage overrides shared by both coordination pipelines."""
import functools
import json
import os
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Model:
    key: str
    name: str
    port: int
    local: bool = True

    @property
    def url(self):
        if self.local:
            return f'http://localhost:{self.port}/v1'
        return 'https://api.openai.com' + ('' if self.port == 443 else f':{self.port}') + '/v1'

    @property
    def label(self):
        return self.name.split('/')[-1]

    @property
    def context_length(self):
        if not self.local:
            raise ValueError('Only local deployments have a configured context length')
        return 131072 if self.key in ('g2', 'oss20', 'oss120') else 200000

    def api_key(self):
        if self.local:
            return 'local'
        env = ROOT / '.env'
        for line in env.read_text().splitlines() if env.exists() else []:
            if line.startswith('OPENAI_API_KEY='):
                value = line.partition('=')[2].strip().strip('"\'')
                if value:
                    return value
        key = os.getenv('OPENAI_API_KEY')
        if not key or key == 'local':
            raise RuntimeError('Set OPENAI_API_KEY in .env or the environment for Luna')
        return key

    def check(self):
        if not self.local:
            self.api_key()
            return
        with urlopen(self.url + '/models', timeout=10) as reply:
            served = [m['id'] for m in json.load(reply)['data']]
        if self.name not in served:
            raise RuntimeError(f'Expected {self.name} at {self.url}, found {served}')


MODELS = {m.key: m for m in (
    Model('q4', 'Qwen/Qwen3.5-4B', 7473),
    Model('q9', 'Qwen/Qwen3.5-9B', 7474),
    Model('q27', 'Qwen/Qwen3.5-27B', 7475),
    Model('g2', 'google/gemma-4-E2B-it', 7476),
    Model('g12', 'google/gemma-4-12B-it', 7477),
    Model('g31', 'google/gemma-4-31B-it', 7478),
    Model('oss20', 'openai/gpt-oss-20b', 7479),
    Model('oss120', 'openai/gpt-oss-120b', 7480),
    Model('luna', 'gpt-6-luna', 443, local=False),
)}

ALIASES = {
    'e2b': 'g2', 'e2bl': 'g2',
    'gpt20': 'oss20', 'gptoss20': 'oss20',
    'gpt120': 'oss120', 'gptoss120': 'oss120',
}

# GPT-OSS ignores enable_thinking and always reasons, so its reasoning is set by effort instead. Requests that ask
# for thinking off (team agents) get 'agent', the closest match to Qwen and Gemma with thinking off. Requests that
# ask for thinking on (the reflector) get 'reflector'. Without this, GPT-OSS uses medium.
# At high effort the reflector sometimes spends its whole token cap on reasoning and returns no edit. It is then asked
# once more for the edit itself, at the 'follow_up' effort.
EFFORT = {MODELS[key].name: dict(agent='low', reflector='high', follow_up='low')
          for key in ('oss20', 'oss120')}
FOLLOW_UP = ('Your reply did not contain the requested edit. Stop analyzing. Using the reasoning above, decide now and '
             'return only the JSON object described in the first message, with nothing before or after it.')
FOLLOW_UP_TOKENS = 8192  # with the carried reasoning, still below the 32768 reserved for the first reply
CARRIED_CHARS = 24000  # end of the cut-off reasoning shown to the model again, about 6000 tokens


def has_object(text):
    try:
        return isinstance(json.loads(text), dict)
    except (TypeError, ValueError):
        return False


def follow_up(create, client, kw, first, effort):
    """Ask once for the missing edit. The result keeps both reasoning texts and the summed token counts."""
    message = first.choices[0].message
    extra = message.model_extra or {}
    thought = extra.get('reasoning') or extra.get('reasoning_content') or ''
    said = '\n\n'.join(t for t in (thought[-CARRIED_CHARS:], message.content) if t) or '(no reply)'
    messages = [*kw['messages'], dict(role='assistant', content=said), dict(role='user', content=FOLLOW_UP)]
    second = create(client, **dict(kw, messages=messages, reasoning_effort=effort,
                                   max_tokens=min(kw.get('max_tokens') or FOLLOW_UP_TOKENS, FOLLOW_UP_TOKENS)))
    reply = second.choices[0].message
    extra = reply.model_extra or {}
    reply.reasoning = (f'{thought}\n\n[no edit, finish={first.choices[0].finish_reason}. Follow-up at {effort} effort]\n\n'
                       + (extra.get('reasoning') or extra.get('reasoning_content') or ''))
    if first.usage and second.usage:
        for k in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
            setattr(second.usage, k, getattr(first.usage, k) + getattr(second.usage, k))
    return second


def apply_effort(models, *, json_follow_up=True):
    """Set reasoning effort and optionally retry missing JSON edits. GEPA expects fenced prose.
    Does nothing unless a planned model is listed in EFFORT."""
    if not any(m.name in EFFORT for m in models):
        return
    from openai.resources.chat.completions import AsyncCompletions, Completions

    followed = set()  # a prompt redrawn by mutations.propose_with_retry gets no second follow-up

    def wrap(create):
        if getattr(create, 'adds_effort', False):
            return create

        @functools.wraps(create)
        def wrapped(self, *args, **kw):
            effort = EFFORT.get(kw.get('model'))
            if effort:
                think = ((kw.get('extra_body') or {}).get('chat_template_kwargs') or {}).get('enable_thinking')
                if think not in (True, False):
                    raise ValueError(f"A {kw['model']} request does not set enable_thinking, so its effort is unknown")
                kw.setdefault('reasoning_effort', effort['reflector' if think else 'agent'])
            result = create(self, *args, **kw)
            if json_follow_up and effort and think and hasattr(result, 'choices') and not has_object(result.choices[0].message.content):
                # Independent seeded generations of the same prompt get separate follow-ups.
                prompt = (kw.get('seed'), json.dumps(kw['messages']))
                if prompt not in followed:
                    followed.add(prompt)
                    return follow_up(create, self, kw, result, effort['follow_up'])
            return result
        wrapped.adds_effort = True
        return wrapped
    for cls in (Completions, AsyncCompletions):
        cls.create = wrap(cls.create)


def resolve(name, port=None):
    key = name.strip().lower()
    key = ALIASES.get(key.replace(' ', '').replace('-', ''), key)
    for model in MODELS.values():
        if key in (model.key, model.name.lower(), model.label.lower()):
            port = model.port if port is None else int(port)
            if not 1 <= port <= 65535:
                raise ValueError(f'Invalid port {port}')
            return replace(model, port=port)
    raise ValueError(f'Unknown model {name!r}. Choose from {list(MODELS)}')


def plan(*, include_final=False):
    def stage(role, default):
        name = os.getenv(role + '_MODEL')
        model = resolve(name) if name else default
        port = os.getenv(role + '_PORT')
        return resolve(model.key, port) if port is not None else model

    agent = stage('AGENT', resolve(os.getenv('COORD_DEFAULT', 'q9')))
    models = dict(agent=agent, reflector=stage('REFLECTOR', agent),
                  selection=stage('SELECTION', agent), transfer=stage('TRANSFER', agent))
    scaled = os.getenv('SKILLOPT_SCALED') == '1'
    if scaled and not models['reflector'].local:
        raise ValueError('Scaled SkillOpt requires a local optimizer')
    if include_final:
        models['final'] = stage('FINAL', MODELS['luna'])
    return models


def manifest(folder, **settings):
    """Guard resume against changed models, endpoints, prompts or data."""
    path = folder / 'pipeline.json'
    models = plan()
    config = dict(models={k: asdict(v) for k, v in models.items()}, **settings)
    effort = {m.name: EFFORT[m.name] for m in models.values() if m.name in EFFORT}
    if effort:  # absent for Qwen and Gemma, whose saved manifests must keep matching
        config['reasoning_effort'] = effort
    if path.exists():
        if json.loads(path.read_text()) != config:
            raise RuntimeError(f'Configuration changed in {path}. Choose a fresh output directory.')
    else:
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(config, indent=2) + '\n')


if __name__ == '__main__':
    import sys
    models = plan(include_final='--with-final' in sys.argv)
    for role, model in models.items():
        print(f'{role} = {model.name} at {model.url}')
    if '--preflight' in sys.argv:
        for model in dict.fromkeys(models.values()):
            model.check()
