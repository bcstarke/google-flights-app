# app.py
from flask import Flask, request, jsonify
from controller import FlightController
from flask_cors import CORS
from dotenv import load_dotenv
import logging

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

app = Flask(__name__)
CORS(app)


@app.route('/')
def home():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Flight Search API</title>
        <style>
            body { font-family: Arial, sans-serif; max-width: 800px; margin: 50px auto; padding: 20px; }
            h1 { color: #667eea; }
            pre { background: #f4f4f4; padding: 15px; border-radius: 5px; }
            .endpoint { margin: 20px 0; padding: 15px; border-left: 4px solid #667eea; background: #f9f9f9; }
        </style>
    </head>
    <body>
        <h1>✈️ Flight Search API</h1>
        <p>Multi-agent flight search with real Google Flights and American Airlines award data</p>

        <div class="endpoint">
            <h3>POST /search</h3>
            <p>Search for flights across multiple sources</p>
            <pre>{
    "origin": "JFK",
    "destination": "HND", 
    "outbound_date": "2025-10-30",
    "return_date": "2025-11-10"
}</pre>
        </div>

        <div class="endpoint">
            <h3>GET /health</h3>
            <p>Check API health status</p>
        </div>

        <h3>Features:</h3>
        <ul>
            <li>🌐 Google Flights (cash prices)</li>
            <li>🎁 American Airlines (award availability)</li>
            <li>🧠 Intelligent analysis & recommendations</li>
            <li>⚡ Parallel agent execution</li>
        </ul>
    </body>
    </html>
    """


@app.route('/search', methods=['POST'])
def search():
    """Search for flights using multiple agents"""
    try:
        # Get request data
        data = request.json

        if not data:
            return jsonify({"error": "No JSON data provided"}), 400

        # Validate required fields
        required_fields = ['origin', 'destination', 'outbound_date']
        missing_fields = [field for field in required_fields if not data.get(field)]

        if missing_fields:
            return jsonify({
                "error": f"Missing required fields: {', '.join(missing_fields)}"
            }), 400

        # Build search request
        search_request = {
            "departure_id": data.get('origin'),
            "arrival_id": data.get('destination'),
            "outbound_date": data.get('outbound_date'),
            "return_date": data.get('return_date')
        }

        logging.info(f"New search request: {search_request['departure_id']} → {search_request['arrival_id']}")

        # Execute search using controller
        controller = FlightController()
        analyzed_results = controller.search(search_request)

        return jsonify({
            "success": True,
            "analysis": analyzed_results
        })

    except Exception as e:
        logging.error(f"Search error: {e}", exc_info=True)
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "agents": {
            "google_flights": "active",
            "american_airlines": "active",
            "analysis": "active"
        }
    })


@app.route('/test-aa', methods=['GET'])
def test_aa():
    """Test American Airlines agent independently"""
    try:
        from agents.american_airlines_agent import AmericanAirlinesAgent

        agent = AmericanAirlinesAgent()

        # Test search
        test_request = {
            'departure_id': 'JFK',
            'arrival_id': 'LAX',
            'outbound_date': '2025-11-15',
            'return_date': '2025-11-25'
        }

        results = agent.search(test_request)

        return jsonify({
            "success": True,
            "message": "AA agent test complete",
            "results_count": len(results),
            "sample_result": results[0] if results else None
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


if __name__ == '__main__':
    logging.info("🚀 Starting Flight Search API...")
    logging.info("📍 Listening on http://localhost:8000")
    logging.info("📖 API docs at http://localhost:8000")

    app.run(debug=True, host='0.0.0.0', port=8000)