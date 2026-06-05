import subprocess
import os
import sys

print("=== Running Pipeline ===")
# Run pipeline end-to-end
pipeline_res = subprocess.run(["python", "main.py", "pipeline", "--subset", "100000"], capture_output=True, text=True)
print(pipeline_res.stdout)
print(pipeline_res.stderr)

# Run benchmark specifically and capture output to reports/raw/benchmark_v2_final.txt
print("=== Running Benchmark ===")
benchmark_res = subprocess.run(["python", "main.py", "benchmark"], capture_output=True, text=True)

os.makedirs("reports/raw", exist_ok=True)
with open("reports/raw/benchmark_v2_final.txt", "w", encoding="utf-8") as f:
    f.write(benchmark_res.stdout)
    f.write("\n")
    f.write(benchmark_res.stderr)

print("Benchmark output written to reports/raw/benchmark_v2_final.txt")
print(benchmark_res.stdout)
