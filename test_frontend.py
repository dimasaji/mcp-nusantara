import urllib.request
try:
    with urllib.request.urlopen('http://127.0.0.1:5180', timeout=5) as resp:
        print('Status:', resp.status)
        print(resp.read().decode('utf-8')[:200])
except Exception as e:
    print('Error:', type(e).__name__, e)