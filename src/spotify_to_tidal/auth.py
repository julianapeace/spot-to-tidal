#!/usr/bin/env python3

import sys
import spotipy
import tidalapi
import webbrowser
import yaml

__all__ = [
    'open_spotify_session',
    'open_tidal_session'
]

SPOTIFY_SCOPES = 'playlist-read-private, user-library-read'

def open_spotify_session(config) -> spotipy.Spotify:
    cache_path = config.get('cache_path', f'.cache-{config["username"]}')
    open_browser = config.get('open_browser', True)
    credentials_manager = spotipy.SpotifyOAuth(username=config['username'],
       scope=SPOTIFY_SCOPES,
       client_id=config['client_id'],
       client_secret=config['client_secret'],
       redirect_uri=config['redirect_uri'],
       cache_path=cache_path,
       requests_timeout=2,
       open_browser=open_browser)
    
    # If open_browser=False, we're in a web context and should use web-based flow
    # Check for cached token first
    try:
        token = credentials_manager.get_access_token(as_dict=False, check_cache=True)
        if token:
            return spotipy.Spotify(oauth_manager=credentials_manager)
    except spotipy.SpotifyOauthError:
        pass
    
    # No cached token found - if in web context, return auth URL instead of prompting
    if not open_browser:
        auth_url = credentials_manager.get_authorize_url()
        raise Exception(f"AUTH_REQUIRED:{auth_url}")
    
    # For CLI usage, try to get token (will prompt user)
    try:
        token = credentials_manager.get_access_token(as_dict=False)
        if not token:
            raise spotipy.SpotifyOauthError("No cached token found. User needs to authorize.")
    except spotipy.SpotifyOauthError:
        sys.exit("Error opening Spotify sesion; could not get token for username: ".format(config['username']))

    return spotipy.Spotify(oauth_manager=credentials_manager)

def open_tidal_session(config = None) -> tidalapi.Session:
    try:
        with open('.session.yml', 'r') as session_file:
            previous_session = yaml.safe_load(session_file)
    except OSError:
        previous_session = None

    if config:
        session = tidalapi.Session(config=config)
    else:
        session = tidalapi.Session()
    if previous_session:
        try:
            if session.load_oauth_session(token_type= previous_session['token_type'],
                                   access_token=previous_session['access_token'],
                                   refresh_token=previous_session['refresh_token'] ):
                return session
        except Exception as e:
            print("Error loading previous Tidal Session: \n" + str(e) )

    login, future = session.login_oauth()
    print('Login with the webbrowser: ' + login.verification_uri_complete)
    url = login.verification_uri_complete
    if not url.startswith('https://'):
        url = 'https://' + url
    webbrowser.open(url)
    future.result()
    with open('.session.yml', 'w') as f:
        yaml.dump( {'session_id': session.session_id,
                   'token_type': session.token_type,
                   'access_token': session.access_token,
                   'refresh_token': session.refresh_token}, f )
    return session


