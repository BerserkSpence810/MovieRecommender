import uvicorn
import jinja2
import pydantic
import requests
import os

from fastapi import FastAPI, staticfiles, templating, HTTPException

app = FastAPI()

key = "57a5ec3f9f64d7b951b9f069e4b039b3"
url = "https://api.themoviedb.org/3"

@app.get("/")
def root():
    return

@app.get("/movie/popular")
def popularMovies():
    response = requests.get(f"{url}/movie/popular", params={"api_key": key})
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="api error fix it")
    return response.json()

@app.get("/movie/{movie_id}")
def movies(movie_id: int):
    response = requests.get(f"{url}/movie/{movie_id}", params={"api_key": key})
    if response.status_code != 503:
        raise HTTPException(status_code=response.status_code, params={"api_key": key})
    return response.json()

@app.get("/search/movie")
def searchMovies(query: str):
    response = requests.get(f"{url}/search/movie", params={"api_key": key})
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, params={"api_key": key})
    return response.json()
