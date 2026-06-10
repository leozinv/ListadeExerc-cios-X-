import json
import math
import multiprocessing as mp
import random
import statistics
import time
from pathlib import Path


SIZES = [1_000, 10_000, 100_000]
RUNS = 3
TIMEOUT_SECONDS = 300
SEED = 20260610
OUTPUT_DIR = Path("outputs")
RESULTS_PATH = OUTPUT_DIR / "sorting_results.json"


def quick_sort(values):
    swaps = 0

    def partition(left, right):
        nonlocal swaps
        pivot = values[(left + right) // 2]
        i = left
        j = right
        while i <= j:
            while values[i] < pivot:
                i += 1
            while values[j] > pivot:
                j -= 1
            if i <= j:
                if i != j:
                    values[i], values[j] = values[j], values[i]
                    swaps += 1
                i += 1
                j -= 1
        return i, j

    stack = [(0, len(values) - 1)]
    while stack:
        left, right = stack.pop()
        if left >= right:
            continue
        i, j = partition(left, right)
        if left < j:
            stack.append((left, j))
        if i < right:
            stack.append((i, right))

    return swaps


def merge_sort(values):
    movements = 0
    aux = values[:]

    def sort(left, right):
        nonlocal movements
        if right - left <= 1:
            return

        middle = (left + right) // 2
        sort(left, middle)
        sort(middle, right)

        i = left
        j = middle
        k = left

        aux[left:right] = values[left:right]
        while i < middle and j < right:
            if aux[i] <= aux[j]:
                values[k] = aux[i]
                i += 1
            else:
                values[k] = aux[j]
                j += 1
            movements += 1
            k += 1

        while i < middle:
            values[k] = aux[i]
            movements += 1
            i += 1
            k += 1

        while j < right:
            values[k] = aux[j]
            movements += 1
            j += 1
            k += 1

    sort(0, len(values))
    return movements


def heap_sort(values):
    swaps = 0
    n = len(values)

    def swap(i, j):
        nonlocal swaps
        if i != j:
            values[i], values[j] = values[j], values[i]
            swaps += 1

    def sift_down(start, end):
        root = start
        while True:
            child = 2 * root + 1
            if child > end:
                break
            if child + 1 <= end and values[child] < values[child + 1]:
                child += 1
            if values[root] < values[child]:
                swap(root, child)
                root = child
            else:
                break

    for start in range((n - 2) // 2, -1, -1):
        sift_down(start, n - 1)

    for end in range(n - 1, 0, -1):
        swap(0, end)
        sift_down(0, end - 1)

    return swaps


ALGORITHMS = {
    "Quick Sort": {
        "function": quick_sort,
        "operation_label": "trocas",
        "worst_case": "O(n^2)",
        "average_case": "O(n log n)",
    },
    "Merge Sort": {
        "function": merge_sort,
        "operation_label": "movimentacoes",
        "worst_case": "O(n log n)",
        "average_case": "O(n log n)",
    },
    "Heap Sort": {
        "function": heap_sort,
        "operation_label": "trocas",
        "worst_case": "O(n log n)",
        "average_case": "O(n log n)",
    },
}


def generate_vectors():
    rng = random.Random(SEED)
    return {
        size: [rng.randint(0, size * 10) for _ in range(size)]
        for size in SIZES
    }


def run_sort(algorithm_name, original_values, queue):
    values = list(original_values)
    algorithm = ALGORITHMS[algorithm_name]["function"]
    start = time.perf_counter()
    operations = algorithm(values)
    elapsed = time.perf_counter() - start
    queue.put(
        {
            "elapsed": elapsed,
            "operations": operations,
            "sorted": values == sorted(original_values),
        }
    )


def execute_with_timeout(algorithm_name, original_values):
    queue = mp.Queue()
    process = mp.Process(target=run_sort, args=(algorithm_name, original_values, queue))
    process.start()
    process.join(TIMEOUT_SECONDS)

    if process.is_alive():
        process.terminate()
        process.join()
        return {"timeout": True, "elapsed": None, "operations": None, "sorted": False}

    if queue.empty():
        return {"timeout": False, "elapsed": None, "operations": None, "sorted": False}

    result = queue.get()
    result["timeout"] = False
    return result


def summarize_runs(runs):
    times = [run["elapsed"] for run in runs if run["elapsed"] is not None]
    operations = [run["operations"] for run in runs if run["operations"] is not None]
    timed_out = any(run["timeout"] for run in runs)

    return {
        "times": times,
        "mean": statistics.mean(times) if len(times) == RUNS else None,
        "stddev": statistics.stdev(times) if len(times) == RUNS else None,
        "operations": operations[0] if operations else None,
        "timed_out": timed_out,
        "all_sorted": all(run["sorted"] for run in runs),
    }


def main():
    mp.freeze_support()
    OUTPUT_DIR.mkdir(exist_ok=True)
    vectors = generate_vectors()
    results = {
        "metadata": {
            "seed": SEED,
            "runs": RUNS,
            "timeout_seconds": TIMEOUT_SECONDS,
            "sizes": SIZES,
            "algorithms": {
                name: {
                    "operation_label": data["operation_label"],
                    "worst_case": data["worst_case"],
                    "average_case": data["average_case"],
                }
                for name, data in ALGORITHMS.items()
            },
        },
        "rows": [],
    }

    for size in SIZES:
        original_values = vectors[size]
        for algorithm_name in ALGORITHMS:
            runs = []
            for execution in range(1, RUNS + 1):
                result = execute_with_timeout(algorithm_name, original_values)
                result["execution"] = execution
                runs.append(result)
                if result["timeout"]:
                    break

            summary = summarize_runs(runs)
            row = {
                "algorithm": algorithm_name,
                "size": size,
                "time_1": runs[0]["elapsed"] if len(runs) >= 1 else None,
                "time_2": runs[1]["elapsed"] if len(runs) >= 2 else None,
                "time_3": runs[2]["elapsed"] if len(runs) >= 3 else None,
                "mean": summary["mean"],
                "stddev": summary["stddev"],
                "operations": summary["operations"],
                "operation_label": ALGORITHMS[algorithm_name]["operation_label"],
                "worst_case": ALGORITHMS[algorithm_name]["worst_case"],
                "average_case": ALGORITHMS[algorithm_name]["average_case"],
                "status": "Timeout > 5 min" if summary["timed_out"] else "OK",
                "all_sorted": summary["all_sorted"],
            }
            results["rows"].append(row)

            print(
                f"{algorithm_name:10s} n={size:6d} "
                f"status={row['status']:15s} "
                f"mean={format_seconds(row['mean'])} "
                f"operations={row['operations']}"
            )

    RESULTS_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nResultados salvos em {RESULTS_PATH}")


def format_seconds(value):
    if value is None or math.isnan(value):
        return "N/A"
    return f"{value:.6f}s"


if __name__ == "__main__":
    main()
