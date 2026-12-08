import requests

with requests.get('http://127.0.0.1:5000/stream', stream=True) as r:
    print('status', r.status_code)
    for line in r.iter_lines(decode_unicode=True):
        if line:
            print('LINE:', line)
            break
