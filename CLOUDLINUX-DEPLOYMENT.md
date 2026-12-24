# Setup Python App

Use this archive with the cPanel **Setup Python App** / CloudLinux Python Selector interface.

The startup file is **eastwood_wsgi.py** and the application entry point is **application**. The selector can generate its own passenger_wsgi.py wrapper. Keep the two filenames distinct.

For an existing installation, back up the application folder and database first. Upload just eastwood_wsgi.py from this archive into the existing application folder. In Setup Python App, change the startup file to eastwood_wsgi.py, set the entry point to application, save and restart. Keep your existing database and uploaded media.

For a fresh installation, extract the archive into the application root and use the same settings. Select the domain egl.eastwoodphoneaccessories.co.ke and the root URL path. Use Python 3.10 or newer.
