import uvicorn
import jinja2
import pydantic
import requests
import os

from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse

app = FastAPI()
templates = Jinja2Templates(directory="templates")
key = "57a5ec3f9f64d7b951b9f069e4b039b3"
url = "https://api.themoviedb.org/3"

@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/search", response_class=HTMLResponse)
async def search(request: Request, query: str = ""):
    movies = []
    error = None

    if query:
        response = requests.get(f"{url}/search/movie", params={"api_key": key})
        if response.status_code == 200:
            data = response.json()
            movies = data.get("results", [])
        else:
                error = f"API Error: {response.status_code}"

    return templates.TemplateResponse(
        "search.html",
        {"request": request, "movies": movies, "query": query, "error": error}
    )

@app.get("/api/movie/popular")
def get_popular_movies(page: int = 1):
    response = requests.get(
        f"{url}/movie/popular",
        params={"api_key": key, "page": page}
    )
    if response.status_code != 200:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"{response.text}"
        )
    return response.json()

@app.get("/api/movie/{movie_id}")
def get_movie(movie_id: int):
    response = requests.get(
        f"{url}/movie/{movie_id}",
        params={"api_key": key}
    )
    if response.status_code != 200:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"TMDB API error: {response.text}"
        )
    return response.json()

@app.get("/movie/{movie_id}", response_class=HTMLResponse)
async def movie_detail(request: Request, movie_id: int):
    try:
        response = requests.get(
            f"{url}/movie/{movie_id}",
            params={"api_key": key}
        )
        if response.status_code == 200:
            movie = response.json()
            return templates.TemplateResponse(
                "movie.html",
                {"request": request, "movie": movie}
            )
        else:
            raise HTTPException(status_code=response.status_code, detail="Movie not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/search/movie")
def search_movies(query: str, page: int = 1):
    if not query.strip():
        raise HTTPException(status_code=400, detail="Query parameter cannot be empty")
    
    response = requests.get(
        f"{url}/search/movie",
        params={"api_key": key, "query": query, "page": page}
    )
    if response.status_code != 200:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"TMDB API error: {response.text}"
        )
    return response.json()