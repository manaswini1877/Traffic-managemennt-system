import requests

files = {'file': ('test.mp4', b'dummy content', 'video/mp4')}
headers = {'Authorization': 'Bearer demo-token'}
resp = requests.post('http://localhost:8000/api/video/upload', files=files, headers=headers)
print(f"Status Code: {resp.status_code}")
print(f"Response: {resp.text}")
