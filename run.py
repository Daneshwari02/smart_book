import uvicorn
import sys

def main():
    print("==================================================================")
    print("            Smart Phonebook System - Start Runner                 ")
    print("==================================================================")
    print("  * Starting FastAPI backend server...")
    print("  * Serving SQLite Database on: contacts.db")
    print("  * UI Web Application: http://127.0.0.1:8000")
    print("  * OpenAPI swagger API docs: http://127.0.0.1:8000/docs")
    print("==================================================================")
    print("Press Ctrl+C to terminate the server.\n")
    
    try:
        uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
    except KeyboardInterrupt:
        print("\nShutdown signal received. Server terminated.")
        sys.exit(0)

if __name__ == "__main__":
    main()
