"""一键启动入口：python run.py（可用环境变量 PORT / HOST 覆盖监听地址）。"""
import os

import uvicorn


if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    print(f"小阳灵子启动中： http://127.0.0.1:{port}  （老人端 / ，家属端 /family ，接口文档 /docs）")
    uvicorn.run("app.main:app", host=host, port=port, reload=False)