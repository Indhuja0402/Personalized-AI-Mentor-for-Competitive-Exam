from app import create_app
from app.models.user import User
from app.utils.jwt_helper import generate_token

app = create_app()
with app.app_context():
    user = User.objects.first()
    token = generate_token(str(user.id))
    
    with app.test_client() as client:
        res = client.get('/api/practice/mock/questions', headers={'Authorization': 'Bearer ' + token})
        print("Status", res.status_code)
        print("Data", res.data.decode('utf-8'))
