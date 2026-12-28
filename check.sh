#!/bin/sh
# Runs every test, including the check that doc links work, in small batches side by side: each batch has its own temporary
# folder. With words, only the tests with one of them in their name, such as `./check.sh backup note`.
cd "$(dirname "$0")/tests" || exit 1
names=$(python3 -c '
import sys, unittest
def names(tests):
    return [tests.id()] if isinstance(tests, unittest.TestCase) else [name for test in tests for name in names(test)]
found = [name for name in names(unittest.defaultTestLoader.discover(".")) if any(word in name.lower() for word in sys.argv[1:] or [""])]
print("\n".join(found))' "$@")
[ -n "$names" ] || { echo "No test has that in its name."; exit 1; }
echo "$names" | xargs -P "$(getconf _NPROCESSORS_ONLN)" -n 5 sh -c '
  out=$(python3 -m unittest "$@" 2>&1) || { echo "$out"; exit 1; }' sh || { echo "Some tests failed."; exit 1; }
echo "All $(echo "$names" | wc -l | tr -d " ") tests passed."
