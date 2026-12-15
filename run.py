import os
from waitress import serve
from app import create_app

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"Serving GM University Student Management Portal on 0.0.0.0:{port} (Waitress, 4 threads)")
    serve(create_app(), host="0.0.0.0", port=port, threads=4)
