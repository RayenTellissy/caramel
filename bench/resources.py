"""Sample CPU and resident memory on macOS, separately from the reported trials."""
import csv
import subprocess
import sys
import time

from run import PRIMARY, serve, servers


def snapshot(server, driver):
    out = subprocess.check_output(
        ["ps", "-p", f"{server},{driver}", "-o", "pid=,time=,rss="], text=True
    )
    samples = {}
    for line in out.splitlines():
        pid, cpu, rss = line.split()
        minutes, seconds = cpu.split(":")
        samples[int(pid)] = (int(minutes) * 60 + float(seconds), int(rss) / 1024)
    return time.monotonic(), samples


def measure(name, case):
    with serve(name) as (port, server):
        cmd = ["bin/bench-load", "-port", str(port), "-case", case, "-clients", "32",
               "-warmup", "1s", "-duration", "3s"]
        with subprocess.Popen(cmd, stdout=subprocess.DEVNULL) as driver:
            time.sleep(1.25)
            start, before = snapshot(server, driver.pid)
            time.sleep(2)
            stop, after = snapshot(server, driver.pid)
            if driver.wait() != 0:
                raise RuntimeError(f"Failed load check for {name} {case}")
            cpu = [(after[pid][0] - before[pid][0]) / (stop - start) for pid in (server, driver.pid)]
            return [name, case, *(round(n, 2) for n in cpu), round(after[server][1], 1)]


if __name__ == "__main__":
    if sys.platform != "darwin":
        sys.exit("This diagnostic uses macOS ps time and RSS formats.")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["server", "case", "server_cpu_cores", "driver_cpu_cores", "server_rss_mib"])
    for name in servers:
        cases = ["get", "post", "cart"]
        if name in PRIMARY:
            cases.extend(["mixed", "catalog"])
        for case in cases:
            writer.writerow(measure(name, case))
