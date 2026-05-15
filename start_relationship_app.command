#!/bin/zsh
cd /Users/solmaz/relationship_app || exit 1
REL_APP_HOST="0.0.0.0" REL_APP_PORT="8050" python3 app.py
