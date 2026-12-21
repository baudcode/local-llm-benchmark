import sys, re
raw = sys.stdin.read()
clean = re.sub(r'\x1b\[[0-9;]*m', '', raw)
matches = re.findall(r'Fetching 183 files:[^\r\n]*?\]', clean)
if matches:
    print(matches[-1])
