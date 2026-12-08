from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

import admin
import auth
import db
import public
from config import Config


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

    db.init_app(app)
    auth.init_oauth(app)
    app.before_request(auth.check_csrf)
    app.jinja_env.globals["csrf_token"] = auth.csrf_token

    app.register_blueprint(auth.bp)
    app.register_blueprint(public.bp)
    app.register_blueprint(admin.bp)
    return app


if __name__ == "__main__":
    import os

    create_app().run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=Config.DEBUG)
