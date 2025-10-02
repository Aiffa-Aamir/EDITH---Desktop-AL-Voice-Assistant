import asyncio
import aiohttp
import requests
from PIL import Image
import os
import time
from dotenv import dotenv_values
import logging
from pathlib import Path

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load environment variables
env_vars = dotenv_values('.env')
HUGGINGFACE_API_KEY = env_vars.get('HuggingFaceAPIKey')

if not HUGGINGFACE_API_KEY:
    logger.error("HuggingFaceAPIKey not found in .env file")
    exit(1)

# API configuration
API_URL = "https://api-inference.huggingface.co/models/stabilityai/stable-diffusion-xl-base-1.0"
headers = {"Authorization": f"Bearer {HUGGINGFACE_API_KEY}"}

# Create necessary directories
DATA_DIR = Path("Data")
FRONTEND_DIR = Path("Frontend/Files")
DATA_DIR.mkdir(exist_ok=True)
FRONTEND_DIR.mkdir(parents=True, exist_ok=True)

class ImageGenerator:
    def __init__(self):
        self.session = None
        
    async def __aenter__(self):
        self.session = aiohttp.ClientSession(headers=headers)
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def query_huggingface(self, payload: dict, retry_count: int = 3) -> bytes:
        """Query Hugging Face API with retry logic"""
        for attempt in range(retry_count):
            try:
                async with self.session.post(API_URL, json=payload, timeout=aiohttp.ClientTimeout(total=120)) as response:
                    
                    if response.status == 200:
                        image_data = await response.read()
                        logger.info(f"Successfully generated image (attempt {attempt + 1})")
                        return image_data
                    
                    elif response.status == 503:
                        # Model is loading, wait and retry
                        wait_time = 10 * (attempt + 1)
                        logger.warning(f"Model loading, waiting {wait_time} seconds...")
                        await asyncio.sleep(wait_time)
                        continue
                    
                    else:
                        error_text = await response.text()
                        logger.error(f"API Error {response.status}: {error_text}")
                        if attempt == retry_count - 1:
                            raise Exception(f"API returned status {response.status}: {error_text}")
                        
            except asyncio.TimeoutError:
                logger.warning(f"Timeout on attempt {attempt + 1}")
                if attempt == retry_count - 1:
                    raise Exception("Request timed out after multiple attempts")
                    
            except Exception as e:
                logger.error(f"Error on attempt {attempt + 1}: {str(e)}")
                if attempt == retry_count - 1:
                    raise
        
        raise Exception("Failed to generate image after all retries")

    async def generate_single_image(self, prompt: str, image_num: int) -> str:
        """Generate a single image and save it"""
        try:
            # Enhanced prompt with quality parameters
            enhanced_prompt = f"{prompt}, high quality, 4K, detailed, sharp focus, professional photography"
            
            payload = {
                "inputs": enhanced_prompt,
                "parameters": {
                    "num_inference_steps": 20,
                    "guidance_scale": 7.5,
                }
            }
            
            logger.info(f"Generating image {image_num} for: {prompt}")
            
            image_bytes = await self.query_huggingface(payload)
            
            # Save the image
            filename = f"{prompt.replace(' ', '_').replace('/', '_')}_{image_num}.jpg"
            filepath = DATA_DIR / filename
            
            with open(filepath, "wb") as f:
                f.write(image_bytes)
            
            logger.info(f"Saved image: {filepath}")
            return str(filepath)
            
        except Exception as e:
            logger.error(f"Failed to generate image {image_num}: {str(e)}")
            raise

    async def generate_images(self, prompt: str, num_images: int = 4) -> list:
        """Generate multiple images concurrently"""
        tasks = []
        for i in range(num_images):
            task = self.generate_single_image(prompt, i + 1)
            tasks.append(task)
        
        # Add small delay between requests to avoid rate limiting
        results = []
        for i, task in enumerate(tasks):
            if i > 0:
                await asyncio.sleep(2)  # 2 second delay between requests
            try:
                result = await task
                results.append(result)
            except Exception as e:
                logger.error(f"Task {i + 1} failed: {e}")
                continue
        
        return results

def open_images(prompt: str):
    """Open and display generated images"""
    try:
        prompt_clean = prompt.replace(" ", "_").replace("/", "_")
        
        for i in range(1, 5):
            image_path = DATA_DIR / f"{prompt_clean}_{i}.jpg"
            
            if image_path.exists():
                try:
                    img = Image.open(image_path)
                    logger.info(f"Opening image: {image_path}")
                    img.show()
                    time.sleep(1)  # Small delay between opening images
                except Exception as e:
                    logger.error(f"Failed to open image {image_path}: {e}")
            else:
                logger.warning(f"Image not found: {image_path}")
                
    except Exception as e:
        logger.error(f"Error opening images: {e}")

async def generate_images_async(prompt: str) -> bool:
    """Main async function to generate images"""
    try:
        logger.info(f"Starting image generation for: {prompt}")
        
        async with ImageGenerator() as generator:
            results = await generator.generate_images(prompt)
            
            if results:
                logger.info(f"Successfully generated {len(results)} images")
                return True
            else:
                logger.error("No images were generated")
                return False
                
    except Exception as e:
        logger.error(f"Image generation failed: {e}")
        return False

def GenerateImages(prompt: str) -> bool:
    """Synchronous wrapper for image generation - without file writing"""
    try:
        # Run the async generation
        success = asyncio.run(generate_images_async(prompt))
        
        # Open images if generation was successful
        if success:
            open_images(prompt)
        
        return success
        
    except Exception as e:
        logger.error(f"GenerateImages failed: {e}")
        return False

# def monitor_requests():
#     """Monitor for image generation requests"""
#     status_file = FRONTEND_DIR / "ImageGeneration.data"
    
#     # Initialize the status file if it doesn't exist
#     if not status_file.exists():
#         with open(status_file, "w") as f:
#             f.write("None,False")
    
#     logger.info("Image generation service started. Monitoring for requests...")
    
#     while True:
#         try:
#             with open(status_file, "r") as f:
#                 data = f.read().strip()
            
#             if "," in data:
#                 parts = data.split(",", 1)
#                 if len(parts) == 2:
#                     prompt, status = parts
                    
#                     if status.lower() == "true" and prompt and prompt.lower() != "none":
#                         logger.info(f"Received image generation request: {prompt}")
                        
#                         # Process the request
#                         GenerateImages(prompt)
                        
#                     elif status.lower() == "processing":
#                         # Still processing, wait
#                         time.sleep(2)
#                     else:
#                         # No active request, wait before checking again
#                         time.sleep(1)
#                 else:
#                     time.sleep(1)
#             else:
#                 time.sleep(1)
                
#         except KeyboardInterrupt:
#             logger.info("Service stopped by user")
#             break
#         except Exception as e:
#             logger.error(f"Error in monitor loop: {e}")
#             time.sleep(5)
def monitor_requests():
    """Monitor for image generation requests with condition checking"""
    status_file = FRONTEND_DIR / "ImageGeneration.data"
    
    # Initialize the status file if it doesn't exist
    if not status_file.exists():
        with open(status_file, "w") as f:
            f.write("None,False\n")
    
    logger.info("Image generation service started. Monitoring for requests...")
    
    while True:
        try:
            with open(status_file, "r") as f:
                lines = f.readlines()
            
            updated_lines = []
            found_work = False
            
            for line in lines:
                line = line.strip()
                if "," in line:
                    parts = line.split(",", 1)
                    if len(parts) == 2:
                        prompt, status = parts
                        
                        # Check if this is a True condition that needs processing
                        if status.lower() == "true" and prompt and prompt.lower() != "none":
                            logger.info(f"Processing image generation for: {prompt}")
                            found_work = True
                            
                            # Update status to Processing first
                            updated_lines.append(f"{prompt},Processing\n")
                            
                            # Process this request
                            success = GenerateImages(prompt)
                            
                            # Update to False,False after completion (as you mentioned)
                            if success:
                                updated_lines[-1] = f"{prompt},False,False\n"
                                logger.info(f"Completed generation for: {prompt}")
                            else:
                                updated_lines[-1] = f"{prompt},False,Error\n"
                                logger.error(f"Failed generation for: {prompt}")
                                
                        else:
                            # Keep the line as is if no processing needed
                            updated_lines.append(line + "\n")
                    else:
                        updated_lines.append(line + "\n")
                else:
                    updated_lines.append(line + "\n")
            
            # Write back all lines (with updates)
            if found_work:
                with open(status_file, "w") as f:
                    f.writelines(updated_lines)
                logger.info("Updated status file with completion status")
            
            # Wait before checking again
            time.sleep(2)
                
        except KeyboardInterrupt:
            logger.info("Service stopped by user")
            break
        except Exception as e:
            logger.error(f"Error in monitor loop: {e}")
            time.sleep(5)

def test_image_generation():
    """Test function to verify image generation works"""
    test_prompt = "a beautiful sunset over mountains"
    logger.info("Running image generation test...")
    
    success = GenerateImages(test_prompt)
    
    if success:
        logger.info("✅ Image generation test PASSED")
    else:
        logger.error("❌ Image generation test FAILED")
    
    return success

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        # Command line mode - generate images for given prompt
        prompt = " ".join(sys.argv[1:])
        logger.info(f"Command line generation for: {prompt}")
        success = GenerateImages(prompt)
        exit(0 if success else 1)
    else:
        # Check if we should run tests
        test_file = Path("test_image_generation.flag")
        if test_file.exists():
            test_image_generation()
            test_file.unlink()  # Remove test flag
        else:
            # Start monitoring service
            monitor_requests()