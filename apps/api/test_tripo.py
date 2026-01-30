"""
Test Tripo API directly to diagnose 3D generation issues.
"""
import httpx
import asyncio
import base64
import os

TRIPO_API_KEY = "tsk_bfcGTzje0a02TUefdBxSNcYg7XGZZsq9wYrhR7TWQR8"
TRIPO_BASE_URL = "https://api.tripo3d.ai/v2/openapi"

async def test_tripo_with_base64():
    """Test Tripo API with base64 encoded image."""
    
    # Read the biryani.jpg image
    image_path = "/app/biryani.jpg"  # Will be mounted in container
    
    if not os.path.exists(image_path):
        print(f"Image not found at {image_path}")
        # Try alternative path
        image_path = "biryani.jpg"
        if not os.path.exists(image_path):
            print("Image not found!")
            return
    
    print(f"Reading image from: {image_path}")
    
    with open(image_path, "rb") as f:
        image_data = f.read()
    
    # Convert to base64
    image_base64 = base64.b64encode(image_data).decode('utf-8')
    print(f"Image size: {len(image_data)} bytes")
    print(f"Base64 length: {len(image_base64)} chars")
    
    # Determine mime type
    if image_path.lower().endswith('.png'):
        mime_type = "image/png"
    elif image_path.lower().endswith('.jpg') or image_path.lower().endswith('.jpeg'):
        mime_type = "image/jpeg"
    else:
        mime_type = "image/jpeg"
    
    print(f"MIME type: {mime_type}")
    
    async with httpx.AsyncClient(timeout=120.0) as client:
        print("\n--- Testing Tripo API ---")
        print(f"API Key: {TRIPO_API_KEY[:20]}...")
        
        # First, check account balance
        print("\n1. Checking account balance...")
        try:
            balance_response = await client.get(
                f"{TRIPO_BASE_URL}/user/balance",
                headers={
                    "Authorization": f"Bearer {TRIPO_API_KEY}",
                }
            )
            print(f"Balance response: {balance_response.status_code}")
            print(f"Balance data: {balance_response.text}")
        except Exception as e:
            print(f"Balance check error: {e}")
        
        # Try creating a task with base64 image
        print("\n2. Creating image-to-3D task with base64...")
        try:
            response = await client.post(
                f"{TRIPO_BASE_URL}/task",
                headers={
                    "Authorization": f"Bearer {TRIPO_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "type": "image_to_model",
                    "file": {
                        "type": "base64",
                        "data": image_base64,
                        "file_type": "jpg" if "jpeg" in mime_type or "jpg" in mime_type else "png",
                    },
                },
                timeout=120.0,
            )
            
            print(f"Response status: {response.status_code}")
            print(f"Response headers: {dict(response.headers)}")
            print(f"Response body: {response.text}")
            
            if response.status_code == 200:
                data = response.json()
                if data.get("code") == 0:
                    task_id = data.get("data", {}).get("task_id")
                    print(f"\nTask created successfully! Task ID: {task_id}")
                    
                    # Poll for status
                    print("\n3. Polling for task status...")
                    for i in range(30):  # Poll for up to 5 minutes
                        await asyncio.sleep(10)
                        
                        status_response = await client.get(
                            f"{TRIPO_BASE_URL}/task/{task_id}",
                            headers={
                                "Authorization": f"Bearer {TRIPO_API_KEY}",
                            }
                        )
                        
                        status_data = status_response.json()
                        print(f"Poll {i+1}: {status_data}")
                        
                        if status_data.get("code") == 0:
                            task_status = status_data.get("data", {}).get("status")
                            progress = status_data.get("data", {}).get("progress", 0)
                            print(f"  Status: {task_status}, Progress: {progress}%")
                            
                            if task_status == "success":
                                output = status_data.get("data", {}).get("output", {})
                                model_url = output.get("model")
                                print(f"\n SUCCESS! Model URL: {model_url}")
                                return model_url
                            elif task_status == "failed":
                                print(f"\n FAILED!")
                                return None
                else:
                    print(f"API error code: {data.get('code')}")
                    print(f"API message: {data.get('message')}")
                    
        except httpx.TimeoutException as e:
            print(f"Timeout error: {e}")
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_tripo_with_base64())
