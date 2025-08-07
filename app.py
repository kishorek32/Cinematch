from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import requests
import os
import pandas as pd
import matplotlib.pyplot as plt
import mysql.connector
from mysql.connector import errorcode

app = Flask(__name__)
app.secret_key = 'your_secret_key'

TMDB_API_KEY = "64270cfedbe3933ef55f0be854ba29a2"
TMDB_BASE_URL = "https://api.themoviedb.org/3"

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="root",
        database="cinematch"
    )

def setup_database():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(255) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS watched_movies (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                movie_id BIGINT,
                title TEXT,
                rating INT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS liked_movies (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                movie_id BIGINT,
                title TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS genres (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                genre VARCHAR(255),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')

        cursor.execute("SELECT * FROM users WHERE username = %s", ('demo',))
        if cursor.fetchone() is None:
            cursor.execute("INSERT INTO users (username, password) VALUES (%s, %s)", ('demo', 'password'))

        conn.commit()
        conn.close()
        print("✅ MySQL Database initialized successfully.")
    except mysql.connector.Error as err:
        print("❌ Database error:", err)

setup_database()

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username = %s AND password = %s", (username, password))
        user = cursor.fetchone()

        if user:
            session['username'] = username
            session['user_id'] = user[0]
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error="Invalid username or password.")

    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username, password) VALUES (%s, %s)", (username, password))
            conn.commit()
            conn.close()
            return redirect(url_for('login'))
        except mysql.connector.IntegrityError:
            conn.close()
            return render_template('register.html', error="Username already exists.")

    return render_template('register.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('username', None)
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT movie_id, title, rating FROM watched_movies WHERE user_id = %s", (session['user_id'],))
    watched_data = cursor.fetchall()

    cursor.execute("SELECT movie_id, title FROM liked_movies WHERE user_id = %s", (session['user_id'],))
    liked_data = cursor.fetchall()

    cursor.execute("SELECT genre FROM genres WHERE user_id = %s", (session['user_id'],))
    genres = [row[0] for row in cursor.fetchall()]

    conn.close()
    return render_template('dashboard.html', watched_data=watched_data, liked_data=liked_data, genres=genres)

@app.route('/add_watched_movie', methods=['POST'])
def add_watched_movie():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})

    data = request.json
    movie_id = data.get('movie_id')
    title = data.get('title')
    rating = data.get('rating')

    if not all([movie_id, title, rating]):
        return jsonify({'success': False, 'message': 'Missing data'})

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO watched_movies (user_id, movie_id, title, rating) VALUES (%s, %s, %s, %s)",
        (session['user_id'], movie_id, title, rating)
    )
    conn.commit()
    conn.close()

    return jsonify({'success': True})
@app.route('/delete_watched_movie/<int:movie_id>', methods=['POST'])
def delete_watched_movie(movie_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM watched_movies WHERE user_id = %s AND movie_id = %s",
        (session['user_id'], movie_id)
    )
    conn.commit()
    conn.close()
    
    return jsonify({'success': True})

@app.route('/delete_liked_movie/<int:movie_id>', methods=['POST'])
def delete_liked_movie(movie_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM liked_movies WHERE user_id = %s AND movie_id = %s",
        (session['user_id'], movie_id)
    )
    conn.commit()
    conn.close()
    
    return jsonify({'success': True})

@app.route('/add_liked_movie', methods=['POST'])
def add_liked_movie():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})

    data = request.json
    movie_id = data.get('movie_id')
    title = data.get('title')

    if not all([movie_id, title]):
        return jsonify({'success': False, 'message': 'Missing data'})

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO liked_movies (user_id, movie_id, title) VALUES (%s, %s, %s)",
        (session['user_id'], movie_id, title)
    )
    conn.commit()
    conn.close()

    return jsonify({'success': True})

@app.route('/add_genre', methods=['POST'])
def add_genre():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})

    data = request.json
    genre = data.get('genre')

    if not genre:
        return jsonify({'success': False, 'message': 'Missing genre'})

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO genres (user_id, genre) VALUES (%s, %s)", (session['user_id'], genre))
    conn.commit()
    conn.close()

    return jsonify({'success': True})

@app.route('/generate_rating_chart')
def generate_rating_chart():
    if 'user_id' not in session:
        return "Not logged in", 401

    conn = get_db_connection()
    query = "SELECT title, rating FROM watched_movies WHERE user_id = %s ORDER BY id DESC LIMIT 10"
    df = pd.read_sql(query, conn, params=(session['user_id'],))
    conn.close()

def get_movie_details(movie_id):
    """Helper function to get movie details from TMDB API."""
    url = f"{TMDB_BASE_URL}/movie/{movie_id}?api_key={TMDB_API_KEY}"
    response = requests.get(url)
    if response.status_code == 200:
        return response.json()
    return None


@app.route('/recommendations')
def recommendations():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    conn = get_db_connection()
    # Use dictionary=True to get column names
    cursor = conn.cursor(dictionary=True)

    # Get IDs of movies the user has already seen
    cursor.execute("SELECT movie_id FROM watched_movies WHERE user_id = %s", (user_id,))
    watched_movie_ids = {row['movie_id'] for row in cursor.fetchall()}
    
    cursor.execute("SELECT movie_id FROM liked_movies WHERE user_id = %s", (user_id,))
    liked_movie_ids = {row['movie_id'] for row in cursor.fetchall()}

    all_seen_movie_ids = watched_movie_ids.union(liked_movie_ids)

    # Find the last liked movie to use as a seed
    cursor.execute("SELECT movie_id FROM liked_movies WHERE user_id = %s ORDER BY id DESC LIMIT 1", (user_id,))
    last_liked_movie = cursor.fetchone()
    
    conn.close()

    recommended_movies = []
    api_url = ""

    if last_liked_movie:
        # Get recommendations based on the user's last liked movie
        seed_movie_id = last_liked_movie['movie_id']
        api_url = f"{TMDB_BASE_URL}/movie/{seed_movie_id}/recommendations?api_key={TMDB_API_KEY}"
    else:
        # Fallback to popular movies if the user has no liked movies
        api_url = f"{TMDB_BASE_URL}/movie/popular?api_key={TMDB_API_KEY}"

    try:
        response = requests.get(api_url)
        response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)
        data = response.json()
        
        # Filter out movies the user has already seen and ensure they have a poster
        for movie in data.get('results', []):
            if movie.get('id') and movie.get('poster_path'):
                if movie['id'] not in all_seen_movie_ids:
                    recommended_movies.append(movie)
    except requests.exceptions.RequestException as e:
        print(f"API request failed: {e}")
        # Optionally, you can pass an error message to the template
        return render_template('recommendations.html', movies=[], error="Could not fetch recommendations.")

    return render_template('recommendations.html', movies=recommended_movies)


    if df.empty:
        plt.figure(figsize=(10, 6))
        plt.title('Your Recent Movie Ratings')
        plt.xlabel('Movies')
        plt.ylabel('Rating')
        plt.ylim(0, 10)
        plt.xticks([])
        plt.savefig('static/images/rating_trend.png')
        return "Chart generated"

    plt.figure(figsize=(10, 6))
    bars = plt.bar(df['title'], df['rating'], color='skyblue')
    plt.title('Your Recent Movie Ratings')
    plt.xlabel('Movies')
    plt.ylabel('Rating')
    plt.ylim(0, 10)
    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()

    os.makedirs('static/images', exist_ok=True)
    plt.savefig('static/images/rating_trend.png')
    plt.close()

    return "Chart generated"

if __name__ == '__main__':
    os.makedirs('static/images', exist_ok=True)
    app.run(debug=True)
