from fastapi import FastAPI, Request
from database import save_log

app = FastAPI()

@app.get("/")
def home():
    return {
        "message": "IoT API Security Platform Running"
    }


@app.post("/device/data")
async def receive_device_data(request: Request):

    data = await request.json()

    print("Received Device Data:", data)

    # save traffic log
    save_log(data)

    return {
        "status": "success",
        "message": "Data received"
    }