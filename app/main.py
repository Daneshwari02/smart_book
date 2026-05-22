import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.routes import auth_routes, contact_routes

# Create database tables if they do not exist
init_db()

app = FastAPI(
    title="Smart Phonebook API",
    description="REST API for managing and searching contacts efficiently using in-memory structures.",
    version="1.0.0"
)

# Enable CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth_routes.router)
app.include_router(contact_routes.router)

@app.get("/")
def get_welcome():
    static_welcome = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "welcome.html")
    if os.path.exists(static_welcome):
        return FileResponse(static_welcome)
    return {"message": "Welcome to Smart Phonebook API. Welcome UI file not found."}

@app.get("/app")
def get_app():
    static_index = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "index.html")
    if os.path.exists(static_index):
        return FileResponse(static_index)
    return {"message": "Smart Phonebook App UI file not found."}

# Mount the static folder to serve styles, scripts, and media files
# We mount this last so it doesn't override the router paths
static_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")
os.makedirs(static_dir, exist_ok=True)
os.makedirs(os.path.join(static_dir, "css"), exist_ok=True)
os.makedirs(os.path.join(static_dir, "js"), exist_ok=True)

app.mount("/", StaticFiles(directory=static_dir), name="static")
