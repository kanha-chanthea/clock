import requests
import sys

url = 'http://127.0.0.1:5000/stream'
print('Connecting to', url)
with requests.get(url, stream=True) as r:
    if r.status_code != 200:
        print('Bad status', r.status_code)
        sys.exit(1)
    for line in r.iter_lines(decode_unicode=True):
        if line:
            s = line.strip()
            print('LINE:', s)
            if s.startswith('data:'):
                data = s[len('data:'):].strip()
                print('EVENT DATA:', data)
                break
print('SSE client exiting')
