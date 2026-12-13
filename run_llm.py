"""Seat an LLM at a Bluff table through OpenRouter and log everything.

    python run_llm.py --model anthropic/claude-haiku-5.5 --games 100 --workers 8

Table: the LLM, the best all-round bot ("Shark": counting + memory + trick), a Counter and a
coin-flipper, seats shuffled every game. Each game is appended to results/llm_runs/<model>.jsonl with the
full event log (including real cards), every LLM decision and its reason, and the cost.
Re-running continues where it stopped. --budget stops the run when that many dollars are spent.
The key comes from OPENROUTER_API_KEY or the project's .env file and is never printed.
"""
import argparse
import json
import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from bluff import Game, RandomBot, CounterBot, ToolkitBot
from bluff.llm_bot import LLMBot
from bluff.openrouter import OpenRouter, load_key

ROOT = os.path.dirname(os.path.abspath(__file__))
lock = threading.Lock()


def jsonable(x):
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    return x


def play_one(model, key, label, game_no, seed):
    client = OpenRouter(model, key=key)
    llm = LLMBot(client, name=label)
    shark = ToolkitBot(count=True, memory=True, trick=True, name='Shark')
    bots = [llm, shark, CounterBot(), RandomBot()]
    random.Random(seed).shuffle(bots)
    g = Game(bots, seed=seed, record=True)
    llm.game = g
    t = time.time()
    result = g.play()
    winner = bots[result['winner']].name if result['winner'] is not None else None
    return {
        'game': game_no, 'seed': seed, 'model': model, 'seats': [b.name for b in bots],
        'winner': winner, 'steps': result['steps'], 'seconds': round(time.time() - t, 1),
        'llm_calls': llm.calls, 'fallbacks': dict(llm.fallbacks), 'fallback_log': llm.fallback_log,
        'cost': round(client.cost, 6),
        'prompt_tokens': client.prompt_tokens, 'completion_tokens': client.completion_tokens,
        'stats': {bots[p].name: dict(c) for p, c in result['stats'].items()},
        'decisions': jsonable(llm.decisions), 'events': jsonable(result['events']),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--label', default=None, help='name shown in results, e.g. "Claude Haiku 5.5"')
    ap.add_argument('--games', type=int, default=20)
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--budget', type=float, default=1.5, help='stop after this many dollars')
    args = ap.parse_args()
    label = args.label or args.model.split('/')[-1]
    key = load_key()
    out_dir = os.path.join(ROOT, 'results', 'llm_runs')
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, args.model.replace('/', '__') + '.jsonl')
    done = set()
    spent = 0.0
    if os.path.exists(path):
        for line in open(path, encoding='utf-8'):
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            done.add(rec['game'])
            spent += rec.get('cost', 0)
    todo = [g for g in range(args.games) if g not in done]
    print(f'{label}: {len(done)} games already done (${spent:.3f}), {len(todo)} to play', flush=True)
    wins = {}
    stop = threading.Event()

    def run(game_no):
        if stop.is_set():
            return None
        return play_one(args.model, key, label, game_no, seed=10_000 + game_no)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run, g) for g in todo]
        for f in as_completed(futures):
            try:
                rec = f.result()
            except Exception as e:
                print('game failed:', str(e)[:200], flush=True)
                continue
            if rec is None:
                continue
            with lock:
                with open(path, 'a', encoding='utf-8') as fh:
                    fh.write(json.dumps(rec) + '\n')
                spent += rec['cost']
                wins[rec['winner']] = wins.get(rec['winner'], 0) + 1
                fb = sum(rec['fallbacks'].values())
                print(f"game {rec['game']:3d}: winner {rec['winner']:9s} | {rec['llm_calls']} calls, {fb} fallbacks, "
                      f"${rec['cost']:.4f}, {rec['seconds']}s | total ${spent:.3f}", flush=True)
                if spent >= args.budget:
                    print(f'budget of ${args.budget} reached, stopping', flush=True)
                    stop.set()
    print('wins this run:', wins, f'| spent so far ${spent:.3f}', flush=True)


if __name__ == '__main__':
    main()
