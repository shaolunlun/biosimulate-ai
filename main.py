"""
main.py -- run this to see the agent in action.

Two ways to use it:

    python main.py
        runs a small built-in demo task (needs no extra libraries)

    python main.py "count the vowels in the word hackathon"
        runs ANY task you type, straight from the terminal --
        no code editing needed.

This is your "thin loop". Get THIS working first, before you build
anything fancier -- it proves all your keys and tools are wired up.
"""

import sys
from agent import solve

# The default demo task. Chosen so it needs only built-in Python
# (no installs), meaning your first-ever run has nothing extra to break.
DEFAULT_TASK = (
    "Here is some sales data as text: "
    "'Alice,120\nBob,340\nCara,90\nDan,275'. "
    "Each line is 'name,revenue'. Print the total revenue "
    "and the name of the top seller."
)

if __name__ == "__main__":
    # sys.argv is the list of words typed on the command line.
    # sys.argv[0] is always the script name ("main.py"); anything after
    # that is what the user typed. If they typed a task, use it.
    if len(sys.argv) > 1:
        task = " ".join(sys.argv[1:])
    else:
        task = DEFAULT_TASK

    solve(task)

    # Tip: if your task needs a library, pass it in, e.g.:
    #   solve(task, packages=["pandas"])
