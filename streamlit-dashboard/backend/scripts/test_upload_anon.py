import requests

API = "http://localhost:8000"

def do_upload():
    csv = "date,month,region,product,category,units,revenue,cost,profit,customer_segment\n2026-01-01,Jan,East,Widget,A,10,100,60,40,Consumer"
    files = {"file": ("anon.csv", csv.encode("utf-8"))}
    r = requests.post(f"{API}/upload/", files=files, timeout=10)
    print("status", r.status_code)
    try:
        print(r.json())
    except Exception:
        print(r.text)

if __name__ == '__main__':
    do_upload()
