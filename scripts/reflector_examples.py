"""Select examples for reflection without changing which rollouts are scored."""


def worst_per_task(episodes, task_key, score):
    # Both runners return repeats in request order. Keep the first on a tie.
    examples = {}
    for episode in sorted(episodes, key=score):
        examples.setdefault(task_key(episode), episode)
    return list(examples.values())
