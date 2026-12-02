import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def read_cnf(path):
    variables = {}
    clauses = []
    header = None

    #c 1 a
    #p cnf 5 11
    #-1 -2 3 0

    for line in path.read_text().splitlines():
        fields = line.split()
        if not fields:
            continue

        if fields[0] == "c":
            if len(fields) == 3 and fields[1].isdigit():
                variables[fields[2]] = int(fields[1])
        elif fields[0] == "p":
            if len(fields) != 4 or fields[1] != "cnf":
                raise ValueError("Invalid CNF header")
            header = (int(fields[2]), int(fields[3]))
        else:
            literals = [int(value) for value in fields]
            if literals[-1] != 0 or 0 in literals[:-1]:
                raise ValueError("Invalid clause format")
            clauses.append(literals[:-1])

    if header is None or header[1] != len(clauses):
        raise ValueError("Invalid CNF clause count or missing header")

    return variables, clauses, header


def read_assignment(output): #decode sat assignment
    assignment = {}

    #v -1 2 -3 4 5 0

    for line in output.splitlines():
        fields = line.split()
        if fields and fields[0] == "v":
            for token in fields[1:]:
                literal = int(token)
                if literal != 0:
                    var = abs(literal)
                    value = literal > 0
                    if var in assignment and assignment[var] != value:
                        raise ValueError("Conflicting SAT assignments")
                    assignment[var] = value

    return assignment
    #creates dictionary 1: False, 2: True, 3: False ... 


def primary_inputs(gold, tmp):
    shutil.copyfile(gold, tmp / "gold_input.v")
    subprocess.run(
        ["yosys", "-q", "-p",
         "read_verilog -sv gold_input.v; write_json gold.json"],
        cwd=tmp, check=True
    )
    modules = json.loads((tmp / "gold.json").read_text())["modules"]
    if len(modules) != 1:
        raise ValueError("Expected one module in gold circuit")

    ports = next(iter(modules.values()))["ports"]
    inputs = []
    for name, port in ports.items():
        if len(port["bits"]) != 1 or port["direction"] == "inout":
            raise ValueError("Only scalar input/output ports are supported")
        if port["direction"] == "input":
            inputs.append(name)
    return sorted(inputs)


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
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            cnf_path = tmp / "miter.cnf"

            print("Generating CNF...", flush=True)
            with cnf_path.open("w") as cnf_file:
                subprocess.run(
                    [str(repo / "target/debug/examples/cnf_demo"), #** changed bc cargo was hanging 
                     str(gold), str(gate)],
                    cwd=repo, stdout=cnf_file, check=True
                )

            variables, clauses, (num_vars, num_clauses) = read_cnf(cnf_path)
            print(f"CNF: {num_vars} variables, {num_clauses} clauses")

            print("Running CaDiCaL...", flush=True)
            result = subprocess.run(
                ["cadical", str(cnf_path)],
                capture_output=True, text=True
            )

            if result.returncode == 10:
                assignment = read_assignment(result.stdout)
                for clause in clauses: #sanity check
                    if not any(assignment.get(abs(lit)) == (lit > 0)
                               for lit in clause):
                        raise ValueError("SAT witness does not satisfy the CNF")

                counterexample = {}
                for name in primary_inputs(gold, tmp):
                    if name not in variables or variables[name] not in assignment:
                        raise ValueError(f"Missing assignment for input {name}")
                    counterexample[name] = int(assignment[variables[name]])

                print("Result: NOT EQUIVALENT (SAT)")
                print("Counterexample:")
                for name, value in counterexample.items():
                    print(f"  {name} = {value}")

            elif result.returncode == 20:
                print("Result: EQUIVALENT (UNSAT)")
            elif result.returncode == 0:
                print("Result: UNKNOWN")
                return 2
            else:
                print(f"SAT solver failed: exit code {result.returncode}")
                print(result.stdout, result.stderr)
                return 1

    except (OSError, subprocess.CalledProcessError, ValueError, KeyError) as error:
        print(f"Verification failed: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
