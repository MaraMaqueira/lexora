"""Synthetic local search benchmark; no user library is read."""
from pathlib import Path
import sys
from statistics import median
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lexora.core import Trigger, search

if __name__ == '__main__':
    for n in (100, 1000, 10000):
        rows = [Trigger(str(i), 'Template', ':item' + str(i),
                        'Sample response ' * 100) for i in range(n)]
        for query in (':item0', 'response', 'respnse'):
            times = []
            for _ in range(3):
                start = perf_counter()
                search(rows, query)
                times.append((perf_counter() - start) * 1000)
            print(f'{n:5} {query:10} {median(times):9.2f} ms')
