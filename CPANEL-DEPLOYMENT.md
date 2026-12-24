# Eastwood Global deployment

Target domain: http://egl.eastwoodphoneaccessories.co.ke/

## Hosting requirements

This is a Python 3.10+ application using SQLite and WSGI. It needs a hosting plan that can run a Python WSGI application and write to its application directory. The archive includes `passenger_wsgi.py` for Passenger-based cPanel Application Manager. A static-only hosting plan cannot run it.

## Upload and register

1. In cPanel, confirm **Application Manager** is available under **Software**. If it is missing, ask the host whether Python WSGI/Passenger hosting is available for this account. Some hosts offer a different Web Apps interface; ask how to register a Python WSGI callable named `application` in `passenger_wsgi.py`.
2. In **File Manager**, create an application folder such as `eastwood_app` in the account home directory, outside `public_html`. Upload `eastwood-cpanel.zip` there and select **Extract**. The extracted folder should contain `passenger_wsgi.py`, `app.py`, `eastwood.db`, and `static/` together.
3. In **Application Manager**, register the application. Select the deployment domain `egl.eastwoodphoneaccessories.co.ke`, use the application folder as the application path, and select the root base URL if this site should occupy the whole subdomain. Keep any existing site backup before changing its deployment.
4. Register or deploy the application. The host must provide a compatible Python runtime and allow the application to write its SQLite database and uploaded media. There are no third-party Python dependencies to install.
5. Open the domain and check Home, About, Services, Portfolio, Insights, Contact and the admin page. If startup fails, use the application log in cPanel or ask the host to inspect Passenger startup errors.
6. In **Admin → Website → SEO**, confirm the public site URL. The archive sets it to the HTTP domain above. If the host serves the site over HTTPS, change it to the HTTPS URL. Check `/sitemap.xml` and `/robots.txt` afterward.

## Data included

The archive contains a snapshot of published/active public content and referenced local media. It excludes account records, inquiries, and unapproved testimonials. The application initializes its own installation on first startup. Existing local member counts are therefore not migrated. Keep a separate backup of the original installation if historical data must be retained.

## References

- https://docs.cpanel.net/cpanel/software/application-manager/
- https://docs.cpanel.net/knowledge-base/web-services/how-to-install-a-python-wsgi-application/
- https://docs.cpanel.net/cpanel/files/file-manager/
