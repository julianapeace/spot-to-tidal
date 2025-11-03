#!/usr/bin/env python3

from flask import Flask, render_template, request, jsonify
import spotipy
import tidalapi
import sys
import logging
import asyncio
from spotify_to_tidal import auth, sync as _sync

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__)

SPOTIFY_SCOPES = 'playlist-read-private, user-library-read'

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/sync', methods=['POST'])
def sync():
    try:
        data = request.json
        spotify_client_id = data.get('spotify_client_id')
        spotify_username = data.get('spotify_username')
        spotify_playlist_uri = data.get('spotify_playlist_uri')
        
        if not all([spotify_client_id, spotify_username, spotify_playlist_uri]):
            return jsonify({'error': 'Missing required fields'}), 400
        
        spotify_client_secret = data.get('spotify_client_secret')
        
        if not spotify_client_secret:
            return jsonify({'error': 'Spotify client secret is required'}), 400
        
        logger.info(f"Starting sync for playlist: {spotify_playlist_uri}")
        
        # Create Spotify config
        spotify_config = {
            'client_id': spotify_client_id,
            'client_secret': spotify_client_secret,
            'username': spotify_username,
            'redirect_uri': 'http://127.0.0.1:8888/callback',
            'open_browser': False
        }
        
        # Open Spotify session
        try:
            logger.info("Opening Spotify session...")
            spotify_session = auth.open_spotify_session(spotify_config)
            logger.info("Spotify session opened successfully")
        except Exception as e:
            logger.error(f"Failed to open Spotify session: {str(e)}")
            return jsonify({'error': f'Failed to open Spotify session: {str(e)}'}), 500
        
        # Open Tidal session (this will use existing session if available)
        try:
            logger.info("Opening Tidal session...")
            tidal_session = auth.open_tidal_session()
            if not tidal_session.check_login():
                logger.error("Tidal session not logged in")
                return jsonify({'error': 'Tidal authentication required. Please run the CLI version first to authenticate.'}), 500
            logger.info("Tidal session opened successfully")
        except Exception as e:
            logger.error(f"Failed to open Tidal session: {str(e)}")
            return jsonify({'error': f'Failed to open Tidal session: {str(e)}'}), 500
        
        # Get Spotify playlist
        try:
            logger.info(f"Getting Spotify playlist: {spotify_playlist_uri}")
            spotify_playlist = spotify_session.playlist(spotify_playlist_uri)
            logger.info(f"Found Spotify playlist: {spotify_playlist['name']}")
        except Exception as e:
            logger.error(f"Failed to get Spotify playlist: {str(e)}")
            return jsonify({'error': f'Failed to get Spotify playlist: {str(e)}'}), 500
        
        # Find or create corresponding Tidal playlist
        try:
            logger.info("Getting Tidal playlists...")
            tidal_playlists = _sync.get_tidal_playlists_wrapper(tidal_session)
            tidal_playlist_tuple = _sync.pick_tidal_playlist_for_spotify_playlist(spotify_playlist, tidal_playlists)
            spotify_playlist, tidal_playlist = tidal_playlist_tuple
            logger.info(f"Tidal playlist: {tidal_playlist.name if tidal_playlist else 'Will create new playlist'}")
        except Exception as e:
            logger.error(f"Failed to get Tidal playlists: {str(e)}")
            return jsonify({'error': f'Failed to get Tidal playlists: {str(e)}'}), 500
        
        # Perform the sync
        try:
            logger.info("Starting playlist sync...")
            config = {
                'max_concurrency': 10,
                'rate_limit': 10,
                'sync_favorites_default': False
            }
            
            # Run the sync
            _sync.sync_playlists_wrapper(spotify_session, tidal_session, [tidal_playlist_tuple], config)
            
            logger.info("Playlist sync completed successfully")
            return jsonify({
                'success': True,
                'message': f'Successfully synced playlist "{spotify_playlist["name"]}" to Tidal!'
            })
            
        except Exception as e:
            logger.error(f"Failed during sync: {str(e)}")
            return jsonify({'error': f'Sync failed: {str(e)}'}), 500
            
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return jsonify({'error': f'Unexpected error: {str(e)}'}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)

