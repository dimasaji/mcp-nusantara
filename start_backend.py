import sys
sys.path.insert(0, 'C:/Users/dmaza/mcp-starter/backend')
from app.main import app
import uvicorn
uvicorn.run(app, host='127.0.0.1', port=8000)