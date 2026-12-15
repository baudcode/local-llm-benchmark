import json
from llm_bench import paths

WEIGHTS = {
    "bre": {"compact": 30, "padded": 30, "bars": 20, "boundary": 20},
    "ere": {"ordinary": 25, "boundary": 25, "unrelated": 25, "malformed": 25},
    "captures": {"valid": 70, "mismatch": 15, "invalid": 15},
    "raw": {"ordinary": 20, "boundaries": 30, "order": 20, "partial": 20, "stress": 10},
    "monitor": {"clean": 20, "latest": 25, "partial": 20, "color": 15, "empty": 10, "stress": 10},
}

def cases(kind, public):
    if not public:
        return hidden(kind)
    if kind == "monitor":
        rows = json.loads((paths.ROOT / "docs" / "regex-progress-cases.json").read_text())
    else:
        rows = json.loads((paths.ROOT / "docs" / "regex-exercises.json").read_text())[kind]
    mapping = {
        "bre": {
            "simple-padded": "padded", "hour": "bars", "unknown": "bars",
            "noise-after-close": "boundary", "timestamp": "boundary",
        },
        "ere": {
            "zero-files": "malformed", "over-100": "malformed", "missing-pipe": "malformed",
            "unterminated-only": "malformed", "prefixed-warning": "unrelated", "directory": "unrelated",
            "noise-after-close": "unrelated", "complete": "boundary", "unknown": "boundary",
        },
        "captures": {
            "wrong-denominator": "mismatch", "invalid-timing": "invalid",
        },
        "raw": {
            "mixed": "boundaries", "no-join": "boundaries", "noise-after-close": "boundaries",
            "restart": "order", "partial": "partial", "unterminated-only": "partial",
        },
        "monitor": {
            "sgr": "color", "simple-padded": "color", "restart": "latest", "mixed": "latest",
            "partial": "partial", 'wrong-count': 'empty', 'only-unrelated-totals': 'empty', 'unterminated-only': 'empty', 'no-join': 'empty',
        },
    }
    defaults = {
        "bre": "compact", "ere": "ordinary", "captures": "valid",
        "raw": "ordinary", "monitor": "clean",
    }
    m = mapping.get(kind, {})
    d = defaults.get(kind)
    for row in rows:
        row["group"] = m.get(row["id"], d)
    return rows


def hidden(kind):
    rows = []
    def add(group, text, expected):
        rows.append({"id": f"{group}-{len(rows)}", "input": text, "expected": expected, "group": group})
    a = 'Fetching 183 files:  12%|#2    |22/183 [00:39<04:55,  1.82s/it]'
    b = 'Fetching 183 files:  55%|#5        |101/183 [02:10<01:45,  1.30s/it]'
    c = 'Fetching 183 files: 100%|##########|183/183 [04:00<00:00,  1.31s/it]'
    d = 'Fetching 27 files:  37%|#3        |10/27 [00:05<00:08,  1.20s/it]'
    if kind == 'bre':
        add('compact', a, a)
        add('compact', b, b)
        padded = a.replace('|22/183', '|  22/183')
        add('padded', padded, padded)
        padded = b.replace('|101/183', '| 101/183')
        add('padded', padded, padded)
        add('bars', 'Fetching 183 files:  42%|████▏     |77/183 [01:20<02:10,  1.20s/it]', 'Fetching 183 files:  42%|████▏     |77/183 [01:20<02:10,  1.20s/it]')
        add('bars', 'Fetching 183 files:   0%|      |0/183 [00:00<?, ?it/s]', 'Fetching 183 files:   0%|      |0/183 [00:00<?, ?it/s]')
        add('boundary', '2024-01-15 10:30:00 ' + a, a)
        add('boundary', b + ' [worker]', b)
        add('bars', a.replace('#2    ', ''), a.replace('#2    ', ''))
    elif kind == 'ere':
        add('ordinary', a, True)
        add('ordinary', d, True)
        add('boundary', c, True)
        add('boundary', 'Fetching 183 files:   0%|      |0/183 [00:00<?, ?it/s]', True)
        add('unrelated', '2024-01-15 09:30:00 Fetching 183 files:   0%|      |0/183 [00:00<?, ?it/s]', False)
        add('unrelated', b + ' [worker]', False)
        add('unrelated', 'Downloading model weights', False)
        add('unrelated', 'Processing complete', False)
        add('malformed', 'Fetching 183 files:  12%|#2        |22/183 00:30<03:45,  1.39s/it', False)
        add('malformed', 'Fetching 183 files:  12%|#2       22/183 [00:30<03:45,  1.39s/it]', False)
        add('malformed', 'Fetching 183 files:  12%|#2        |22/183 [00:30<03:45,  1.39s/it', False)
        add('malformed', 'Fetching 183 files:  12%|#2    |22/183 [00:39<04:55,  1.82s/it] extra', False)
        add('malformed', 'Fetching 183 files:  12%|#2        |-5/183 [00:30<03:45,  1.39s/it]', False)
        add('malformed', 'Fetching 183 files: 101%|##########|185/183 [04:00<00:00,  1.31s/it]', False)
        add('malformed', 'Fetching   0 files:   0%|          |0/0 [00:00<?, ?it/s]', False)
        add("boundary", "Fetching 12540 files: 100%|##########|12540/12540 [04:00,  1.31s/it]", True)
        add("boundary", "Fetching 183 files:  12%|#2    |22/99 [00:39<04:55,  1.82s/it]", True)
        add("malformed", "Fetching 0 files:   0%|          |0/0 [00:00<?, ?it/s]", False)
    elif kind == 'captures':
        return hidden_captures()
    elif kind == 'raw':
        add('ordinary', a, [a])
        add('ordinary', d, [])
        add('order', d + '\r' + a, [a])
        add('stress', '\r'.join([a] * 1200 + [b]), [a] * 1200 + [b])
        add('partial', a[:-2] + '\r' + ']', [])
        add('order', b + '\r' + a, [b, a])
        add('boundaries', '2024-01-15 ' + a, [a])
        add('boundaries', b + ' [worker]', [b])
        add('order', a + '\n' + b + '\n' + c, [a, b, c])
        add('partial', 'Fetching 183 files:  12%|#2        |22/183 [00:30', [])
        add('partial', 'Fetching 183 files:  55%|#5        |101/183 [02:10<01:45,  1.30s/it', [])
        add('stress', a[:-1] + 'x' * 50000 + '\r' + ']', [])
        add('boundaries', a[:-1] + '\r\n' + b + '\n' + d, [b])
        add('ordinary', a.replace('#2    |22', '██    | 22'), [a.replace('#2    |22', '██    | 22')])
    elif kind == 'monitor':
        add('clean', a, a)
        add('clean', a + '\n' + b + '\n' + c, c)
        add('latest', '2024-01-15 ' + a + '\n' + b + ' [worker]', b)
        add('latest', d + '\n' + a + '\n' + b, b)
        add('partial', a + '\n' + 'Fetching 183 files:  55%|#5        |101/183 [02:10', a)
        add('partial', 'Fetching 183 files:  12%|#2        |22/183 [00:30', None)
        add('color', '\x1b[32m' + a + '\x1b[0m', a)
        add('color', '\x1b[1;33m' + a + '\x1b[0m\n\x1b[36m' + b + '\x1b[0m', b)
        add('empty', '', None)
        add('latest', b + '\r' + a, a)
        add('color', b.replace('files', '\x1b[32mfiles\x1b[0m'), b)
        add('empty', d, None)
        add('empty', 'no progress here', None)
        add('stress', '\r'.join([a] * 1200) + '\r' + b, b)
        add('stress', '\r'.join([b] * 1200) + '\r' + a, a)
        add('color', a.replace('#2    |22', '\x1b[31m██\x1b[0m    | 22'), a.replace('#2    |22', '██    | 22'))
        add('latest', a + '\r\n' + d, a)
        add('partial', a[:-1] + '\r' + ']', None)
    return rows


def hidden_captures():
    return [
        {
            "id": "valid-1",
            "input": "Fetching 42 files:  50%|####    | 21/42 [00:30<00:30,  1.23s/it]",
            "expected": {
                "percent": "50",
                "current": "21",
                "total": "42",
                "elapsed": "00:30",
                "eta": "00:30",
                "rate": "1.23",
                "unit": "s/it"
            },
            "group": "valid"
        },
        {
            "id": "valid-2",
            "input": "Fetching 250 files:   0%|       |0/250 [00:00<?, ?it/s]",
            "expected": {
                "percent": "0",
                "current": "0",
                "total": "250",
                "elapsed": "00:00",
                "eta": "?",
                "rate": "?",
                "unit": "it/s"
            },
            "group": "valid"
        },
        {
            "id": "valid-3",
            "input": "Fetching 7 files: 100%|████|7/7 [01:02, 0.11it/s]",
            "expected": {
                "percent": "100",
                "current": "7",
                "total": "7",
                "elapsed": "01:02",
                "eta": None,
                "rate": "0.11",
                "unit": "it/s"
            },
            "group": "valid"
        },
        {
            "id": "valid-4",
            "input": "Fetching 99 files:  10%|#|10/99 [01:02:30<11:22:00, 13.00s/it]",
            "expected": {
                "percent": "10",
                "current": "10",
                "total": "99",
                "elapsed": "01:02:30",
                "eta": "11:22:00",
                "rate": "13.00",
                "unit": "s/it"
            },
            "group": "valid"
        },
        {
            "id": "group-mismatch-1",
            "input": "Fetching 42 files:  50%|####    | 21/99 [00:30<00:30,  1.23s/it]",
            "expected": None,
            "group": "mismatch"
        },
        {
            "id": "group-mismatch-2",
            "input": "Fetching 7 files: 100%|████|7/42 [01:02, 0.11it/s]",
            "expected": None,
            "group": "mismatch"
        },
        {
            "id": "group-invalid-1",
            "input": "Fetching 42 files:  50%|####    | 21/42 [ab<00:30,  1.23s/it]",
            "expected": None,
            "group": "invalid"
        },
        {
            "id": "group-invalid-2",
            "input": "Fetching 99 files:  10%|#|10/99 [xx:yy<11:22:00, 13.00s/it]",
            "expected": None,
            "group": "invalid"
        },
    ]
