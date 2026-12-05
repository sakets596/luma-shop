"""PythonAnywhere WSGI configuration template.

On PythonAnywhere, the Web tab generates a WSGI file at a path like
    /var/www/YOURUSERNAME_pythonanywhere_com_wsgi.py
Open that file in the PythonAnywhere editor, DELETE its contents, and paste
the block below — changing YOURUSERNAME to your PythonAnywhere username.

This file is only a reference copy kept in the repo; PythonAnywhere does not
read it from here.
"""
import os
import sys

# 1. Point Python at your project folder (adjust username).
project_home = "/home/YOURUSERNAME/site-shop"
if project_home not in sys.path:
    sys.path.insert(0, project_home)
os.chdir(project_home)

# 2. Load secrets from the .env file you created on the server.
from dotenv import load_dotenv
load_dotenv(os.path.join(project_home, ".env"))

# 3. Expose the Flask app to PythonAnywhere's WSGI server.
from app import app as application  # noqa: E402
