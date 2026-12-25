from app import create_app
from app.models.user import User
from app.utils.jwt_helper import generate_token
import urllib.request
import urllib.error

app = create_app()
with app.app_context():
    user = User.objects.first()
    token = generate_token(str(user.id))
    
    req = urllib.request.Request("http://127.0.0.1:5000/api/practice/mock/questions")
    req.add_header('Authorization', 'Bearer ' + token)
    try:
        with urllib.request.urlopen(req) as res:
            print("Status", res.status)
            print("Response:", res.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        print("HTTP Error:", e.code)
        print(e.read().decode('utf-8'))
    except Exception as e:
        print("Other Error:", e)
