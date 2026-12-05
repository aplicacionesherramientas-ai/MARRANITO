"""app de control financiero personal.

Crea la app de Flask en la variable `app` y registra los controladores.
No lleva SQL ni cálculos de negocio.
"""
from flask import Flask
from controllers.movimientos import bp as movimientos_bp
from controllers.importar import bp as importar_bp

app = Flask(__name__)
app.secret_key = "clave-desarrollo-app-marranito"

app.register_blueprint(movimientos_bp)
app.register_blueprint(importar_bp)


if __name__ == "__main__":
    app.run(debug=True)
