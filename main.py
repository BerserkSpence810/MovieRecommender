import uvicorn
import jinja2
import pydantic
import requests
import os
import sqlite3
import json
from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from openai import OpenAI

app = FastAPI()
templates = Jinja2Templates(directory="templates")
key = "57a5ec3f9f64d7b951b9f069e4b039b3"
url = "https://api.themoviedb.org/3"

def db():
    con = sqlite3.connect("movies.db")
    cur = con.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS ratings (" \
    "id INTEGER PRIMARY KEY AUTOINCREMENT," \
    "movieId INTEGER NOT NULL," \
    "movieTitle TEXT NOT NULL," \
    "moviePoster TEXT," \
    "rating REAL NOT NULL CHECK(rating >= 0 AND rating <= 10)," \
    "review TEXT," \
    "createdAt TEXT DEFAULT CURRENT_TIMESTAMP," \
    "updatedAt TEXT DEFAULT CURRENT_TIMESTAMP)")
    con.commit()
    con.close()

db()

class Rating(BaseModel):
    movieId: int = Field(..., alias='movie_id')
    movieTitle: str = Field(..., alias='movie_title')
    moviePoster: Optional[str] = Field(None, alias='movie_poster')
    rating: float = Field(..., ge=0, le=10)
    review: Optional[str] = None
    
    class Config:
        populate_by_name = True

class Update(BaseModel):
    rating: Optional[float] = Field(None, ge=0, le=10)
    review: Optional[str] = None

@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/search", response_class=HTMLResponse)
async def search(request: Request, query: str = ""):
    movies = []
    error = None

    if query:
        response = requests.get(f"{url}/search/movie", params={"api_key": key, "query": query})
        if response.status_code == 200:
            data = response.json()
            movies = data.get("results", [])
        else:
            error = f"API Error: {response.status_code}"

    return templates.TemplateResponse(
        "search.html",
        {"request": request, "movies": movies, "query": query, "error": error}
    )

@app.get("/myRatings", response_class=HTMLResponse)
async def my_ratings_page(request: Request):
    return templates.TemplateResponse("myRatings.html", {"request": request})

@app.get("/recommendations", response_class=HTMLResponse)
async def recommendations_page(request: Request):
    return templates.TemplateResponse("recommendations.html", {"request": request})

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

@app.get("/api/movie/{movieId}")
def get_movie(movieId: int):
    response = requests.get(
        f"{url}/movie/{movieId}",
        params={"api_key": key}
    )
    if response.status_code != 200:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"TMDB API error: {response.text}"
        )
    return response.json()

@app.get("/movie/{movieId}", response_class=HTMLResponse)
async def movie_detail(request: Request, movieId: int):
    try:
        response = requests.get(
            f"{url}/movie/{movieId}",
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

@app.post("/api/ratings")
def cRating(rating: Rating):
    con = sqlite3.connect("movies.db")
    cur = con.cursor()
    cur.execute("INSERT INTO ratings (movieId, movieTitle, moviePoster, rating, review) VALUES(?, ?, ?, ?, ?)", (rating.movieId, rating.movieTitle, rating.moviePoster, rating.rating, rating.review))
    con.commit()
    rating_id = cur.lastrowid
    con.close()
    return {
        "id": rating_id,
        "message": "Rating Created",
        "rating": rating.model_dump()
    }

@app.get("/api/ratings")
def getRatings(limit: int = 100, offset: int = 0):
    con = sqlite3.connect("movies.db")
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    cur.execute("SELECT * FROM ratings ORDER BY createdAt DESC LIMIT ? OFFSET ?", (limit, offset))

    ratings = [dict(row) for row in cur.fetchall()]

    cur.execute("SELECT COUNT(*) as count FROM ratings")
    total = cur.fetchone()["count"]

    con.close()
    return {
        "ratings": ratings,
        "total": total,
        "limit": limit,
        "offset": offset
    }

@app.get("/api/ratings/{rating_id}")
def get_rating(rating_id: int):
    con = sqlite3.connect('movies.db')
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    
    cur.execute("SELECT * FROM ratings WHERE id = ?", (rating_id,))
    rating = cur.fetchone()
    con.close()
    
    if rating is None:
        raise HTTPException(status_code=404, detail="Rating not found")
    
    return dict(rating)

@app.get("/api/ratings/movie/{movieId}")
def get_ratings_by_movie(movieId: int):
    con = sqlite3.connect('movies.db')
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    
    cur.execute("SELECT * FROM ratings WHERE movieId = ? ORDER BY createdAt DESC", (movieId,))
    ratings = [dict(row) for row in cur.fetchall()]
    con.close()
    
    return {"ratings": ratings, "count": len(ratings)}

@app.put("/api/ratings/{rating_id}")
def update_rating(rating_id: int, rating_update: Update):
    con = sqlite3.connect('movies.db')
    cur = con.cursor()
    cur.execute("SELECT id FROM ratings WHERE id = ?", (rating_id,))

    if cur.fetchone() is None:
        con.close()
        raise HTTPException(status_code=404, detail="Rating not found")
    
    update_fields = []
    params = []
    
    if rating_update.rating is not None:
        update_fields.append("rating = ?")
        params.append(rating_update.rating)
    
    if rating_update.review is not None:
        update_fields.append("review = ?")
        params.append(rating_update.review)
    
    if not update_fields:
        con.close()
        raise HTTPException(status_code=400, detail="No fields to update")

    update_fields.append("updatedAt = CURRENT_TIMESTAMP")
    params.append(rating_id)
    
    query = f"UPDATE ratings SET {', '.join(update_fields)} WHERE id = ?"
    cur.execute(query, params)
    con.commit()
    con.close()
    
    return {"message": "updated"}

@app.delete("/api/ratings/{rating_id}")
def delete_rating(rating_id: int):
    con = sqlite3.connect('movies.db')
    cur = con.cursor()
    cur.execute("DELETE FROM ratings WHERE id = ?", (rating_id,))
    
    if cur.rowcount == 0:
        con.close()
        raise HTTPException(status_code=404, detail="Rating not found")
    
    con.commit()
    con.close()
    
    return {"message": "Rating deleted", "id": rating_id}

@app.get("/api/recommendations")
def get_recommendations(limit: int = 6):
    con = sqlite3.connect('movies.db')
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    
    cur.execute("""
        SELECT movieTitle, rating, review 
        FROM ratings 
        ORDER BY rating DESC, createdAt DESC 
        LIMIT 20
    """)
    
    user_ratings = [dict(row) for row in cur.fetchall()]
    con.close()
    
    if not user_ratings:
        raise HTTPException(
            status_code=404, 
            detail="No ratings found. Rate some movies first to get recommendations!"
        )
    
    ratings_text = "\n".join([
        f"- {r['movieTitle']}: {r['rating']}/10" + 
        (f" - {r['review']}" if r['review'] else "")
        for r in user_ratings
    ])
    
    api_key = os.environ.get("openKey")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="OpenAI API key not configured. Set openKey environment variable."
        )
    
    client = OpenAI(api_key=api_key)
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You are a movie recommendation expert. Based on the user's ratings, suggest movies they would enjoy. Return ONLY a JSON array of movie titles, nothing else. Example format: [\"The Shawshank Redemption\", \"The Godfather\", \"Inception\"]. Make sure the movie titles are accurate and popular films."
                },
                {
                    "role": "user",
                    "content": f"Based on these movie ratings, recommend {limit} similar movies I should watch next:\n\n{ratings_text}"
                }
            ],
            temperature=0.7,
            max_tokens=300
        )
        
        recommendations_text = response.choices[0].message.content.strip()
        
        if recommendations_text.startswith("```"):
            recommendations_text = recommendations_text.split("```")[1]
            if recommendations_text.startswith("json"):
                recommendations_text = recommendations_text[4:]
            recommendations_text = recommendations_text.strip()
        
        recommended_titles = json.loads(recommendations_text)
        
        recommended_movies = []
        for title in recommended_titles[:limit]:
            try:
                tmdb_response = requests.get(
                    f"{url}/search/movie",
                    params={"api_key": key, "query": title, "page": 1}
                )
                
                if tmdb_response.status_code == 200:
                    results = tmdb_response.json().get("results", [])
                    if results:
                        recommended_movies.append(results[0])
            except Exception as e:
                print(f"Error searching for {title}: {e}")
                continue
        
        return {
            "recommendations": recommended_movies,
            "based_on_ratings": len(user_ratings),
            "reasoning": "AI analysis of your rating patterns"
        }
        
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error parsing AI response: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error generating recommendations: {str(e)}"
        )