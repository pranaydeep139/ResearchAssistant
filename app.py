from flask import Flask, request, render_template, Response, stream_with_context
import json
import os
import sys

# Add the directory containing agent.py to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agent import run_autonomous_research_agent # Import your modified agent

app = Flask(__name__)

print("🌐 FLASK: Flask application initialized")
print(f"🌐 FLASK: Python path: {sys.path}")
print(f"🌐 FLASK: Working directory: {os.getcwd()}")

# Ensure your API keys are set in the environment
# For local testing, you can uncomment these lines and replace with your actual keys
# os.environ["GEMINI_API_KEY"] = "YOUR_GEMINI_API_KEY"
# os.environ["SERPAPI_API_KEY"] = "YOUR_SERPAPI_API_KEY"

# Check API key presence at startup
gemini_key_present = bool(os.environ.get("GEMINI_API_KEY"))
serpapi_key_present = bool(os.environ.get("SERPAPI_API_KEY"))
print(f"🔑 API_KEYS: GEMINI_API_KEY present: {gemini_key_present}")
print(f"🔑 API_KEYS: SERPAPI_API_KEY present: {serpapi_key_present}")

@app.route('/')
def index():
    """Serves the main HTML page."""
    print("🌐 FLASK: GET / - Serving index.html")
    try:
        result = render_template('index.html')
        print("🌐 FLASK: Successfully rendered index.html")
        return result
    except Exception as e:
        print(f"❌ FLASK: Error rendering index.html: {str(e)}")
        raise

@app.route('/research', methods=['POST'])
def research_endpoint():
    """
    API endpoint to start the research agent and stream its progress using SSE.
    """
    print("🌐 FLASK: POST /research - Research endpoint called")
    print(f"🌐 FLASK: Request headers: {dict(request.headers)}")
    print(f"🌐 FLASK: Request content type: {request.content_type}")
    
    try:
        data = request.get_json()
        print(f"🌐 FLASK: Parsed JSON data: {data}")
    except Exception as e:
        print(f"❌ FLASK: Error parsing JSON: {str(e)}")
        return json.dumps({"error": "Invalid JSON"}), 400
        
    user_question = data.get('question') if data else None
    print(f"🌐 FLASK: Extracted user question: '{user_question}'")

    if not user_question:
        print("❌ FLASK: No question provided in request")
        return json.dumps({"error": "No question provided"}), 400

    def generate_events():
        print("📡 SSE: Starting event generation stream")
        update_count = 0
        try:
            print("📡 SSE: Sending initial status message")
            yield f"data: {json.dumps({'type': 'status', 'message': 'Starting research agent...'})}\n\n"
            
            print("📡 SSE: Starting research agent generator")
            for update in run_autonomous_research_agent(user_question):
                update_count += 1
                print(f"📡 SSE: Update #{update_count} - Type: {update.get('type', 'unknown')}")
                
                # Send each update as an SSE data packet
                sse_data = json.dumps(update)
                print(f"📡 SSE: Sending update (length: {len(sse_data)} chars)")
                yield f"data: {sse_data}\n\n"
                
        except Exception as e:
            print(f"❌ SSE: Exception in event generation: {str(e)}")
            error_message = f"An error occurred in the agent: {str(e)}"
            yield f"data: {json.dumps({'type': 'error', 'message': error_message})}\n\n"
        finally:
            print(f"📡 SSE: Event generation completed. Total updates sent: {update_count}")
            yield f"data: {json.dumps({'type': 'status', 'message': 'Research stream ended.'})}\n\n"

    # Set content type for Server-Sent Events
    print("📡 SSE: Creating streaming response with text/event-stream mimetype")
    response = Response(stream_with_context(generate_events()), mimetype='text/event-stream')
    print("📡 SSE: Streaming response created, returning to client")
    return response

if __name__ == '__main__':
    print("🚀 STARTUP: Starting Flask application...")
    
    # Check if API keys are set
    print("🚀 STARTUP: Checking API keys...")
    gemini_key = os.environ.get("GEMINI_API_KEY")
    serpapi_key = os.environ.get("SERPAPI_API_KEY")
    
    if not gemini_key:
        print("❌ STARTUP: GEMINI_API_KEY environment variable not set!")
    else:
        print(f"✅ STARTUP: GEMINI_API_KEY present (length: {len(gemini_key)} chars)")
        
    if not serpapi_key:
        print("❌ STARTUP: SERPAPI_API_KEY environment variable not set!")
    else:
        print(f"✅ STARTUP: SERPAPI_API_KEY present (length: {len(serpapi_key)} chars)")
    
    if not gemini_key or not serpapi_key:
        print("❌ STARTUP: Missing required API keys. Exiting.")
        print("ERROR: Please set GEMINI_API_KEY and SERPAPI_API_KEY environment variables.")
        sys.exit(1)
    
    print("🚀 STARTUP: All API keys validated successfully")
    print("🚀 STARTUP: Starting Flask development server...")
    print("🚀 STARTUP: Server will run on http://localhost:5000")
    print("🚀 STARTUP: Debug mode: True, Threaded: True")
    
    app.run(debug=True, threaded=True, port=5000) # threaded=True is important for SSE to work well