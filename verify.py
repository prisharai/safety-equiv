import sys
import subprocess
import tempfile
from pathlib import Path


def main():
    if len(sys.argv) != 3:
        print("Usage: python3 verify.py <gold.v> <gate.v>")
        return 1

    gold = Path(sys.argv[1]).resolve()
    gate = Path(sys.argv[2]).resolve()
    repo = Path(__file__).resolve().parent

    if not gold.is_file() or not gate.is_file():
        print("Error: input file not found.")
        return 1

    try:
        with tempfile.TemporaryDirectory() as tmp: #temp cnf file
            cnf_path = Path(tmp) / "miter.cnf"

            print("Generating CNF...", flush=True)

            with open(cnf_path, "w") as cnf_file:
                subprocess.run(
                    [
                        str(repo / "target/debug/examples/cnf_demo"), #had to change cargo was hanging 
                        str(gold),
                        str(gate)
                    ],
                    cwd=repo,
                    stdout=cnf_file,
                    check=True
                )

            print("Running CaDiCaL...", flush=True)

            result = subprocess.run(
                ["cadical", str(cnf_path)],
                capture_output=True,
                text=True
            )

            if result.returncode == 10:                 #interpreting cadical
                print("Result: NOT EQUIVALENT")

                print("\nSAT assignment:")
                for line in result.stdout.splitlines():
                    if line.startswith("v "):
                        print(line)

            elif result.returncode == 20:
                print("Result: EQUIVALENT")

            elif result.returncode == 0:
                print("Result: UNKNOWN")
                return 2

            else:
                print("Error: SAT solver failed")
                print(result.stderr)
                return 1

    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Verification failed: {error}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())