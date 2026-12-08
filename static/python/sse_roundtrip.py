import requests
import time

print('Connecting to stream...')
with requests.get('http://127.0.0.1:5000/stream', stream=True) as r:
    print('stream status', r.status_code)
    # trigger after a short delay
    time.sleep(1)
    t = requests.get('http://127.0.0.1:5000/trigger?task=RoundTripTest')
    print('trigger response:', t.status_code, t.text)
    for line in r.iter_lines(decode_unicode=True, chunk_size=1):
        if line:
            print('STREAM LINE:', line)
            break
print('done')
