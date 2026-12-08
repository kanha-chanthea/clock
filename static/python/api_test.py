import requests
from datetime import datetime, timedelta

base = 'http://127.0.0.1:5000'
# pick a time 1 minute in the future
t = datetime.now() + timedelta(minutes=1)
time_str = t.strftime('%H:%M')
body = {"time": time_str, "task": "API Test", "days": "Everyday", "enabled": True}
print('Adding alarm at', time_str)
r = requests.post(base + '/add_alarm', json=body)
print('add_alarm status:', r.status_code, r.text)
print('\nSchedule:')
print(requests.get(base + '/schedule').text)
print('\nClients:')
print(requests.get(base + '/debug/clients').text)
print('\nTrigger:')
r2 = requests.get(base + '/trigger', params={'task': 'ManualTest'})
print(r2.status_code, r2.text)
