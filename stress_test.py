""" Mimic concurrent users. Sends a built-in stand-in prompt, so no data files are needed. Runs until stopped with Ctrl+C. """

import sys
import requests
import argparse
from tqdm import tqdm
from openai import OpenAI
from concurrent.futures import ThreadPoolExecutor, as_completed
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

HOST_ADDR = "localhost"

REQUESTS_PER_PASS = 1000  # length of one progress bar
STAND_IN_PROMPT = """A town has 12 bus stops on a loop, numbered 1 to 12. Bus A starts at stop 1 and moves forward 5 stops every 10 minutes. Bus B starts at stop 7 and moves backward 2 stops every 10 minutes. Both leave at 9:00 AM, and positions are compared only at the end of each 10-minute step. When are the two buses first at the same stop, and which stop is it?
Choices:
(A) 9:10 AM, stop 6
(B) 9:30 AM, stop 4
(C) 10:00 AM, stop 7
(D) They are never at the same stop

Think through the problem and provide your step-by-step reasoning. After that, print 'The answer is (X)', where X is the answer choice (one capital letter), at the end of your response."""

def get_model_names(ports: list[int], addr: str = HOST_ADDR):
    """Gets the name of LLM deployed by VLLM on specified ports."""

    session = requests.Session()
    session.mount(
        "http://",
        HTTPAdapter(max_retries=Retry(total=0, connect=0, read=0, redirect=0)),
    )

    port_to_name = {}
    for port in ports:
        base_url = f"http://{addr}:{port}"
        try:
            response = session.get(f"{base_url}/v1/models", timeout=2)
        except requests.exceptions.ConnectionError as exc:
            print(f"WARNING: Skipping port {port}: could not connect ({exc})")
            sys.exit(0)

        response.raise_for_status()
        data = response.json()
        if "data" not in data or not data["data"]:
            print(f"WARNING: No models found on port {port}. Halting execution.")
            sys.exit(0)

        port_to_name[port] = data["data"][0]["id"]
    return port_to_name


def create_prompt(number):
    # The number comes first, so that the server can't reuse the cached question of an earlier request.
    return f"Request {number}.\n{STAND_IN_PROMPT}"


def get_response(prompt, model_selector_idx, model_names, client_dict):
    chosen_model = model_names[model_selector_idx % len(model_names)]
    client = client_dict[chosen_model]
    chat_response = client.chat.completions.create(
            model=chosen_model,
            messages=[
                {"role": "system", "content": "You are a thoughful AI assistant that has read too many soliloquies. When the user asks you a question, think as long and as hard as you can before answering it. Also provide a philosophical and theoretical jusitifcation for why the question is useful."},
                {"role": "user", "content": prompt},
                ]
            )
    return chat_response.choices[0].message.content


if __name__ == "__main__":

    parser = argparse.ArgumentParser()
    parser.add_argument("-p", "--ports", nargs="+", help="List of ports", required=True)
    parser.add_argument("-w", "--workers", type=int, default=10, help="Requests in flight at once (default 10)")
    args = parser.parse_args()
    ports = [int(port) for port in args.ports]
    port_to_name = get_model_names(ports)

    client_dict = {model_name: OpenAI(api_key = "EMPTY",base_url=f"http://{HOST_ADDR}:{port}/v1") for port, model_name in port_to_name.items()}
    model_names = list(client_dict.keys())
    first = 0
    while True:
        prompts = [create_prompt(number) for number in range(first, first + REQUESTS_PER_PASS)]
        first += REQUESTS_PER_PASS
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            future_to_item = {executor.submit(get_response, prompt, idx, model_names, client_dict): prompt for idx, prompt in enumerate(prompts)}
            for future in tqdm(as_completed(future_to_item), total=len(future_to_item)):
                result = future.result()
