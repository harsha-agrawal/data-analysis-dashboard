import requests
import io

API = "http://localhost:8000"

def get_token():
    r = requests.post(f"{API}/auth/token", data={"username":"admin","password":"demo"})
    r.raise_for_status()
    return r.json().get("access_token")

def do_upload(token: str):
    csv = "date,month,region,product,category,units,revenue,cost,profit,customer_segment\n2026-01-01,Jan,East,Widget,A,10,100,60,40,Consumer"
    headers = {"Authorization": f"Bearer {token}"}
    files = {"file": ("test.csv", csv.encode("utf-8"))}
    r = requests.post(f"{API}/upload/", files=files, headers=headers, timeout=10)
    print("status", r.status_code)
    try:
        print(r.json())
    except Exception:
        print(r.text)

if __name__ == '__main__':
    t = get_token()
    do_upload(t)
