# Crop Disease Detection API - Usage Guide

## API Endpoint

**URL:** `http://YOUR_SERVER_IP:5000/api/predict`  
**Method:** `POST`  
**Content-Type:** `multipart/form-data`

## Request Format

### Required Fields
- `file`: Image file (PNG, JPG, or JPEG format)

### Optional Fields
- `crop_type`: Crop type (e.g., "Tomato", "Potato", "Apple")

## Response Format

### Success Response (200 OK)
```json
{
  "success": true,
  "disease": "Tomato Early Blight",
  "disease_code": "Tomato___Early_blight",
  "confidence": 92.45,
  "crop_type": "Tomato",
  "treatment": {
    "chemical": "Apply chlorothalonil or mancozeb",
    "organic": "Use copper fungicides or neem oil",
    "prevention": "Rotate crops and ensure proper spacing"
  },
  "image_url": "http://127.0.0.1:5000/static/uploads/filename.jpg"
}
```

### Error Response (400/500)
```json
{
  "success": false,
  "error": "Error message here"
}
```

## Example: JavaScript Fetch API

```javascript
// HTML
<input type="file" id="imageInput" accept="image/png,image/jpeg,image/jpg">
<button onclick="predictDisease()">Predict Disease</button>

// JavaScript
async function predictDisease() {
    const fileInput = document.getElementById('imageInput');
    const file = fileInput.files[0];
    
    if (!file) {
        alert('Please select an image');
        return;
    }
    
    const formData = new FormData();
    formData.append('file', file);
    formData.append('crop_type', 'Tomato'); // Optional
    
    try {
        const response = await fetch('http://YOUR_SERVER_IP:5000/api/predict', {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        
        if (data.success) {
            console.log('Disease:', data.disease);
            console.log('Confidence:', data.confidence + '%');
            console.log('Treatment:', data.treatment);
            
            // Display results on your website
            document.getElementById('result').innerHTML = `
                <h2>${data.disease}</h2>
                <p>Confidence: ${data.confidence}%</p>
                <h3>Treatment:</h3>
                <p><strong>Chemical:</strong> ${data.treatment.chemical}</p>
                <p><strong>Organic:</strong> ${data.treatment.organic}</p>
                <p><strong>Prevention:</strong> ${data.treatment.prevention}</p>
            `;
        } else {
            console.error('Error:', data.error);
            alert('Prediction failed: ' + data.error);
        }
    } catch (error) {
        console.error('Network error:', error);
        alert('Failed to connect to prediction server');
    }
}
```

## Example: jQuery AJAX

```javascript
function predictDisease() {
    const fileInput = document.getElementById('imageInput');
    const file = fileInput.files[0];
    
    if (!file) {
        alert('Please select an image');
        return;
    }
    
    const formData = new FormData();
    formData.append('file', file);
    formData.append('crop_type', 'Tomato'); // Optional
    
    $.ajax({
        url: 'http://YOUR_SERVER_IP:5000/api/predict',
        type: 'POST',
        data: formData,
        processData: false,
        contentType: false,
        success: function(data) {
            if (data.success) {
                console.log('Disease:', data.disease);
                console.log('Confidence:', data.confidence + '%');
                // Display results
                $('#result').html(`
                    <h2>${data.disease}</h2>
                    <p>Confidence: ${data.confidence}%</p>
                    <h3>Treatment:</h3>
                    <p><strong>Chemical:</strong> ${data.treatment.chemical}</p>
                    <p><strong>Organic:</strong> ${data.treatment.organic}</p>
                    <p><strong>Prevention:</strong> ${data.treatment.prevention}</p>
                `);
            } else {
                alert('Error: ' + data.error);
            }
        },
        error: function(xhr, status, error) {
            alert('Failed to connect: ' + error);
        }
    });
}
```

## Example: Python Requests

```python
import requests

def predict_disease(image_path, crop_type='Unknown'):
    url = 'http://YOUR_SERVER_IP:5000/api/predict'
    
    with open(image_path, 'rb') as f:
        files = {'file': f}
        data = {'crop_type': crop_type}
        
        response = requests.post(url, files=files, data=data)
        result = response.json()
        
        if result['success']:
            print(f"Disease: {result['disease']}")
            print(f"Confidence: {result['confidence']}%")
            print(f"Treatment: {result['treatment']}")
            return result
        else:
            print(f"Error: {result['error']}")
            return None

# Usage
result = predict_disease('path/to/image.jpg', 'Tomato')
```

## CORS Configuration

The API has CORS enabled for `/api/*` routes, allowing requests from any origin. This means external websites can directly call the API.

## Notes

1. **File Size Limit:** Maximum file size is 16MB
2. **Allowed Formats:** PNG, JPG, JPEG only
3. **Server IP:** Replace `YOUR_SERVER_IP` with your actual server IP address (e.g., `192.168.1.100` or your domain name)
4. **Local Testing:** Use `http://127.0.0.1:5000/api/predict` for local testing
5. **Production:** Make sure your firewall allows connections on port 5000

## Supported Disease Classes

The model can detect 38 different disease classes including:
- Apple: Scab, Black Rot, Cedar Rust, Healthy
- Tomato: Early Blight, Late Blight, Bacterial Spot, Leaf Mold, Septoria Leaf Spot, Spider Mites, Target Spot, Yellow Leaf Curl Virus, Mosaic Virus, Healthy
- Potato: Early Blight, Late Blight, Healthy
- Corn: Common Rust, Northern Leaf Blight, Cercospora Leaf Spot, Healthy
- Grape: Black Rot, Esca (Black Measles), Leaf Blight, Healthy
- And many more...

## Troubleshooting

1. **CORS Errors:** Make sure CORS is enabled (already configured in app.py)
2. **Connection Refused:** Check if the server is running and accessible
3. **File Too Large:** Compress image or reduce file size to under 16MB
4. **Invalid File Type:** Only PNG, JPG, JPEG formats are supported

