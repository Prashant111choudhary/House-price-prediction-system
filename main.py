import json
import os
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, session, jsonify

app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = 'your_secret_key_here'  # Change this to a random secret key


class User:
    def __init__(self, username, password):
        self.username = username
        self.password = password
        self.bids = []


class Auction:
    def __init__(self, title, description, start_price, owner, duration_hours=24):
        self.title = title
        self.description = description
        self.start_price = float(start_price)
        self.current_price = float(start_price)
        self.owner = owner
        self.highest_bidder = None
        self.status = "active"
        self.created_at = datetime.now()
        self.end_time = self.created_at + timedelta(hours=duration_hours)
        self.bids = []

    def place_bid(self, user, amount):
        if amount > self.current_price:
            self.current_price = amount
            self.highest_bidder = user.username
            self.bids.append({
                'bidder': user.username,
                'amount': amount,
                'time': datetime.now()
            })
            user.bids.append({
                'auction': self.title,
                'amount': amount,
                'time': datetime.now()
            })
            return True
        return False

    def is_active(self):
        return self.status == "active" and datetime.now() < self.end_time

    def to_dict(self):
        time_left = self.end_time - datetime.now()
        hours_left = time_left.total_seconds() // 3600
        minutes_left = (time_left.total_seconds() % 3600) // 60

        return {
            'title': self.title,
            'description': self.description,
            'start_price': self.start_price,
            'current_price': self.current_price,
            'owner': self.owner,
            'highest_bidder': self.highest_bidder,
            'status': self.status,
            'created_at': self.created_at.isoformat(),
            'end_time': self.end_time.isoformat(),
            'time_left': f"{int(hours_left)}h {int(minutes_left)}m",
            'bids_count': len(self.bids)
        }


class BiddingSystem:
    def __init__(self):
        self.users = {}
        self.auctions = []
        self.load_data()

    def register_user(self, username, password):
        if username in self.users:
            return False
        self.users[username] = User(username, password)
        self.save_data()
        return True

    def login(self, username, password):
        if username in self.users and self.users[username].password == password:
            return True
        return False

    def create_auction(self, title, description, start_price, owner, duration_hours=24):
        auction = Auction(title, description, start_price, owner, duration_hours)
        self.auctions.append(auction)
        self.save_data()
        return auction

    def place_bid_on_auction(self, auction_title, bidder, amount):
        for auction in self.auctions:
            if auction.title == auction_title and auction.is_active():
                if auction.owner != bidder:
                    user = self.users[bidder]
                    return auction.place_bid(user, amount)
        return False

    def get_active_auctions(self):
        return [auction for auction in self.auctions if auction.is_active()]

    def get_auctions_by_user(self, username):
        return [auction for auction in self.auctions if auction.owner == username]

    def save_data(self):
        data = {
            'users': {username: user.password for username, user in self.users.items()},
            'auctions': []
        }

        for auction in self.auctions:
            auction_data = {
                'title': auction.title,
                'description': auction.description,
                'start_price': auction.start_price,
                'current_price': auction.current_price,
                'owner': auction.owner,
                'highest_bidder': auction.highest_bidder,
                'status': auction.status,
                'created_at': auction.created_at.isoformat(),
                'end_time': auction.end_time.isoformat(),
                'bids': auction.bids
            }
            data['auctions'].append(auction_data)

        with open('bidding_system_data.json', 'w') as f:
            json.dump(data, f, indent=4)

    def load_data(self):
        if not os.path.exists('bidding_system_data.json'):
            default_data = {
                'users': {},
                'auctions': []
            }
            with open('bidding_system_data.json', 'w') as f:
                json.dump(default_data, f, indent=4)

        try:
            with open('bidding_system_data.json', 'r') as f:
                data = json.load(f)

            # Load users
            for username, password in data['users'].items():
                self.users[username] = User(username, password)

            # Load auctions
            for auction_data in data['auctions']:
                auction = Auction(
                    auction_data['title'],
                    auction_data['description'],
                    auction_data['start_price'],
                    auction_data['owner']
                )
                auction.current_price = auction_data['current_price']
                auction.highest_bidder = auction_data['highest_bidder']
                auction.status = auction_data['status']
                auction.created_at = datetime.fromisoformat(auction_data['created_at'])
                auction.end_time = datetime.fromisoformat(auction_data['end_time'])
                auction.bids = auction_data['bids']

                self.auctions.append(auction)

        except (json.JSONDecodeError, KeyError, ValueError) as e:
            print(f"Error loading data: {e}")
            self.users = {}
            self.auctions = []


# Create a global instance of the bidding system
bidding_system = BiddingSystem()

DB_FILE = 'bidding_data.json'

def load_data():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, 'r') as f:
            return json.load(f)
    return {'users': {}, 'auctions': []}

def save_data(data):
    with open(DB_FILE, 'w') as f:
        json.dump(data, f, indent=4)

# Flask Routes
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if bidding_system.login(username, password):
        session['username'] = username
        return jsonify({'success': True, 'message': 'Login successful'})
    else:
        return jsonify({'success': False, 'message': 'Invalid credentials'})


@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if bidding_system.register_user(username, password):
        return jsonify({'success': True, 'message': 'Registration successful'})
    else:
        return jsonify({'success': False, 'message': 'Username already exists'})


@app.route('/auctions')
def get_auctions():
    auctions = [auction.to_dict() for auction in bidding_system.get_active_auctions()]
    return jsonify({'auctions': auctions})


@app.route('/create_auction', methods=['POST'])
def create_auction():
    try:
        if 'username' not in session:
            return jsonify({'success': False, 'message': 'You must be logged in to create an auction'})

        # Get data from request
        data = request.get_json()
        print("Received auction data:", data)  # Debug print

        title = data.get('title')
        description = data.get('description')
        start_price = data.get('start_price')

        # Get duration and ensure it's an integer
        duration = data.get('duration', 24)
        try:
            duration = int(duration)  # Convert to integer
        except (ValueError, TypeError):
            duration = 24  # Default value if conversion fails

        # Validate data
        if not title or not title.strip():
            return jsonify({'success': False, 'message': 'Auction title is required'})

        if not description or not description.strip():
            return jsonify({'success': False, 'message': 'Auction description is required'})

        try:
            start_price = float(start_price)
            if start_price <= 0:
                return jsonify({'success': False, 'message': 'Starting price must be greater than 0'})
        except (ValueError, TypeError):
            return jsonify({'success': False, 'message': 'Invalid starting price'})

        # Create the auction
        auction = bidding_system.create_auction(
            title.strip(),
            description.strip(),
            start_price,
            session['username'],
            duration  # Now an integer
        )

        if auction:
            return jsonify({'success': True, 'message': 'Auction created successfully'})
        else:
            return jsonify({'success': False, 'message': 'Failed to create auction'})

    except Exception as e:
        print("Error creating auction:", str(e))
        return jsonify({'success': False, 'message': 'Server error: ' + str(e)})


@app.route('/place_bid', methods=['POST'])
def place_bid():
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})

    data = request.get_json()
    auction_title = data.get('auction_title')
    amount = float(data.get('amount'))

    if bidding_system.place_bid_on_auction(auction_title, session['username'], amount):
        return jsonify({'success': True, 'message': 'Bid placed successfully'})
    else:
        return jsonify({'success': False, 'message': 'Bid failed'})


@app.route('/logout')
def logout():
    session.pop('username', None)
    return jsonify({'success': True, 'message': 'Logged out'})


@app.route('/check_session')
def check_session():
    if 'username' in session:
        return jsonify({'logged_in': True, 'username': session['username']})
    else:
        return jsonify({'logged_in': False})


@app.route('/static/<path:path>')
def serve_static(path):
    return app.send_static_file(path)


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)