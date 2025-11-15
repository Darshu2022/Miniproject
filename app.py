import os
from flask import Flask, render_template, request, jsonify, url_for
from werkzeug.utils import secure_filename
from flask_cors import CORS

# Require TensorFlow and NumPy for real predictions. If missing, the app will
# still start but `/predict` will return a helpful error asking to install TF.
TF_AVAILABLE = True
try:
    import tensorflow as tf
    import numpy as np
except Exception as e:
    TF_AVAILABLE = False
    tf = None
    np = None
    # We'll log at app startup below whether model loading succeeded.

app = Flask(__name__)

# Enable CORS for all routes (allows external websites to access the API)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Attempt to load the trained model once at startup. If TensorFlow or the
# model file is missing, `model` will be None and `/predict` will return a
# descriptive error.
model = None
MODEL_FILENAME = 'trained_model.h5'
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), MODEL_FILENAME)
if TF_AVAILABLE:
    try:
        model = tf.keras.models.load_model(MODEL_PATH, compile=False)
        app.logger.info(f"Loaded trained model from {MODEL_PATH}")
    except Exception as e:
        model = None
        app.logger.error(f"Failed to load model '{MODEL_PATH}': {e}")
else:
    app.logger.error("TensorFlow or NumPy not available in environment. Install them to enable real model predictions.")

# Configure upload folder and allowed extensions
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Google Gemini API Key
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', 'AIzaSyDc-apimoZWIXpwRHpFbtahlnm6Hp_wRKc')
if GEMINI_API_KEY:
    app.logger.info(f"Gemini API Key loaded: {GEMINI_API_KEY[:20]}...")
else:
    app.logger.warning("Gemini API Key not found! Set GEMINI_API_KEY environment variable.")

# Fallback chat configuration: control whether to return heuristic fallback replies
# FALLBACK_CHAT: 'true' (default) to enable fallback, 'false' to disable and return errors
# FALLBACK_DETAIL: 'basic' or 'detailed' to control verbosity of fallback responses
FALLBACK_CHAT = os.environ.get('FALLBACK_CHAT', 'true').lower() in ('1', 'true', 'yes')
FALLBACK_DETAIL = os.environ.get('FALLBACK_DETAIL', 'basic').lower()

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def model_prediction(image_path):
    """Return (result_index, confidence). Uses real model when TF is
    available, otherwise returns a deterministic dummy prediction so the
    frontend can be exercised without heavy deps."""
    if TF_AVAILABLE and model is not None:
        image = tf.keras.preprocessing.image.load_img(image_path, target_size=(128, 128))
        input_arr = tf.keras.preprocessing.image.img_to_array(image)
        input_arr = np.array([input_arr])
        prediction = model.predict(input_arr)
        # Normalize prediction to a numpy array and handle multiple shapes
        try:
            pred_arr = np.asarray(prediction)
        except Exception:
            # fallback: if np can't convert (unlikely when TF present), treat as list
            pred_arr = prediction

        try:
            # If prediction is 2D (batch x classes), take first sample
            if hasattr(pred_arr, 'ndim') and getattr(pred_arr, 'ndim') == 2:
                row = pred_arr[0]
                result_index = int(np.argmax(row))
                confidence = float(row[result_index])
            else:
                # 1D or other: compute argmax on flattened/first element
                result_index = int(np.argmax(pred_arr))
                # try to index into first row if possible for confidence
                try:
                    confidence = float(pred_arr[0][result_index])
                except Exception:
                    try:
                        confidence = float(pred_arr[result_index])
                    except Exception:
                        confidence = None

            return result_index, confidence
        except Exception as e:
            # If anything unexpected happens, raise a clear error for the caller
            raise RuntimeError(f"Failed to interpret model prediction: {e}")

    # If TensorFlow or the model failed to load at startup we cannot produce
    # real predictions. Return a clear error to the caller so the deployment
    # issue can be fixed (install TF / provide model file).
    if not TF_AVAILABLE or model is None:
        raise RuntimeError(
            "Trained model not available. Install TensorFlow and ensure 'trained_model.h5' exists in the project root."
        )

# Disease classes
class_names = ['Apple___Apple_scab', 'Apple___Black_rot', 'Apple___Cedar_apple_rust', 
               'Apple___healthy', 'Blueberry___healthy', 'Cherry_(including_sour)___Powdery_mildew',
               'Cherry_(including_sour)___healthy', 'Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot',
               'Corn_(maize)___Common_rust_', 'Corn_(maize)___Northern_Leaf_Blight',
               'Corn_(maize)___healthy', 'Grape___Black_rot', 'Grape___Esca_(Black_Measles)',
               'Grape___Leaf_blight_(Isariopsis_Leaf_Spot)', 'Grape___healthy',
               'Orange___Haunglongbing_(Citrus_greening)', 'Peach___Bacterial_spot',
               'Peach___healthy', 'Pepper,_bell___Bacterial_spot', 'Pepper,_bell___healthy',
               'Potato___Early_blight', 'Potato___Late_blight', 'Potato___healthy',
               'Raspberry___healthy', 'Soybean___healthy', 'Squash___Powdery_mildew',
               'Strawberry___Leaf_scorch', 'Strawberry___healthy', 'Tomato___Bacterial_spot',
               'Tomato___Early_blight', 'Tomato___Late_blight', 'Tomato___Leaf_Mold',
               'Tomato___Septoria_leaf_spot', 'Tomato___Spider_mites Two-spotted_spider_mite',
               'Tomato___Target_Spot', 'Tomato___Tomato_Yellow_Leaf_Curl_Virus',
               'Tomato___Tomato_mosaic_virus', 'Tomato___healthy']

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/information')
def information():
    return render_template('information.html')

@app.route('/farmer')
def farmer():
    return render_template('farmer.html')

@app.route('/prediction')
def prediction():
    return render_template('prediction.html')


@app.route('/crop-prediction')
def crop_prediction():
    """Additional quick crop prediction page. Keeps upload behavior identical to `/prediction`.
    """
    return render_template('crop_prediction.html')


@app.route('/predict-manual', methods=['POST'])
def predict_manual():
    """Handle manual (non-image) prediction submissions.
    This uses simple, transparent heuristics to produce a best-effort `disease_code` and
    `confidence`. The frontend displays results using `results.html` so UX is consistent.
    """
    try:
        crop_type = request.form.get('crop_type', 'Unknown')
        soil_ph_raw = request.form.get('soil_ph', '')
        moisture = request.form.get('moisture', '')
        symptoms = request.form.get('symptoms', '').strip().lower()
        leaf_spots = bool(request.form.get('leaf_spots'))

        # Normalize soil pH
        try:
            soil_ph = float(soil_ph_raw) if soil_ph_raw != '' else None
        except Exception:
            soil_ph = None

        # Simple heuristic rules (informational only):
        disease_code = None
        confidence = 0.35

        ct = (crop_type or '').lower()
        if 'tomato' in ct:
            if leaf_spots or 'spot' in symptoms or 'brown' in symptoms:
                disease_code = 'Tomato___Early_blight'
                confidence = 0.60
            elif 'mosaic' in symptoms or 'mosaic' in symptoms:
                disease_code = 'Tomato___Tomato_mosaic_virus'
                confidence = 0.55
            else:
                disease_code = 'Tomato___healthy'
                confidence = 0.45

        elif 'potato' in ct:
            if soil_ph is not None and soil_ph < 5.5:
                disease_code = 'Potato___Late_blight'
                confidence = 0.58
            elif leaf_spots or 'blight' in symptoms:
                disease_code = 'Potato___Early_blight'
                confidence = 0.55
            else:
                disease_code = 'Potato___healthy'
                confidence = 0.40

        elif 'apple' in ct:
            if 'rot' in symptoms or 'black' in symptoms:
                disease_code = 'Apple___Black_rot'
                confidence = 0.55
            else:
                disease_code = 'Apple___healthy'
                confidence = 0.40

        else:
            # Unknown/other crops: fall back to a neutral response
            disease_code = 'Unknown'
            confidence = 0.30

        disease_name = disease_code if disease_code == 'Unknown' else disease_code.replace('___', ' ').replace('_', ' ')

        result = {
            'success': True,
            'disease': disease_name,
            'disease_code': disease_code,
            'confidence': round(confidence * 100, 2),
            'crop_type': crop_type,
            'treatment': {
                'chemical': 'Consult local agronomist for targeted chemical treatment',
                'organic': 'Consider improving sanitation, removing infected material, and organic fungicides',
                'prevention': 'Rotate crops, improve drainage, and monitor pH and moisture'
            }
        }

        return render_template('results.html', result=result)

    except Exception as e:
        return render_template('results.html', result={'success': False, 'error': str(e)})

@app.route('/predict', methods=['POST'])
def predict():
    try:
        if 'file' not in request.files:
            return render_template('results.html', result={'success': False, 'error': 'No file uploaded'})
        
        file = request.files['file']
        
        if file.filename == '':
            return render_template('results.html', result={'success': False, 'error': 'No file selected'})
        
        if file and allowed_file(file.filename):
            # Save the uploaded file
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            # Get additional form data
            crop_type = request.form.get('crop_type', 'Unknown')
            
            # Predict disease
            try:
                result_tuple = model_prediction(filepath)
                if isinstance(result_tuple, (tuple, list)) and len(result_tuple) >= 2:
                    result_index, confidence = int(result_tuple[0]), float(result_tuple[1])
                else:
                    result_index = int(result_tuple)
                    confidence = 0.85  # Default confidence if not provided
                
                disease_name = class_names[result_index]
                confidence_percent = confidence * 100 if confidence else 85.0
                
            except Exception as e:
                return render_template('results.html', result={'success': False, 'error': str(e)})
            
            # Treatment recommendations
            treatment_recommendations = {
                'Apple___Apple_scab': {
                    'chemical': 'Apply fungicides like captan or myclobutanil',
                    'organic': 'Use sulfur or copper-based fungicides',
                    'prevention': 'Remove infected leaves and practice good sanitation'
                },
                'Tomato___Early_blight': {
                    'chemical': 'Apply chlorothalonil or mancozeb',
                    'organic': 'Use copper fungicides or neem oil',
                    'prevention': 'Rotate crops and ensure proper spacing'
                },
                'Potato___Early_blight': {
                    'chemical': 'Apply chlorothalonil or mancozeb',
                    'organic': 'Use copper fungicides or neem oil',
                    'prevention': 'Rotate crops and ensure proper spacing'
                },
                'Potato___Late_blight': {
                    'chemical': 'Apply metalaxyl or mancozeb',
                    'organic': 'Use copper-based fungicides',
                    'prevention': 'Destroy infected plants and use resistant varieties'
                },
                'Tomato___Late_blight': {
                    'chemical': 'Apply metalaxyl or mancozeb',
                    'organic': 'Use copper-based fungicides',
                    'prevention': 'Destroy infected plants and use resistant varieties'
                },
                'Apple___Black_rot': {
                    'chemical': 'Apply fungicides containing thiophanate-methyl',
                    'organic': 'Use sulfur-based fungicides',
                    'prevention': 'Prune infected branches and remove fallen fruit'
                },
                'Grape___Black_rot': {
                    'chemical': 'Apply mancozeb or captan',
                    'organic': 'Use copper or sulfur fungicides',
                    'prevention': 'Remove infected plant parts and improve air circulation'
                }
            }
            
            # Get treatment or default
            treatment = treatment_recommendations.get(disease_name, {
                'chemical': 'Consult agricultural expert for specific treatment',
                'organic': 'Use general organic fungicides and improve plant health',
                'prevention': 'Maintain good farming practices, proper watering, and crop rotation'
            })
            
            result = {
                'success': True,
                'disease': disease_name.replace('___', ' ').replace('_', ' '),
                'confidence': confidence_percent,
                'crop_type': crop_type,
                'treatment': treatment,
                'image_url': f'/static/uploads/{filename}'
            }
            
            return render_template('results.html', result=result)
        else:
            return render_template('results.html', result={'success': False, 'error': 'Invalid file type'})
            
    except Exception as e:
        return render_template('results.html', result={'success': False, 'error': str(e)})

@app.route('/static/uploads/<filename>')
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/api/predict', methods=['POST'])
def api_predict():
    """
    API endpoint for external websites.
    Accepts image file and returns JSON response with prediction results.
    """
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'success': False, 'error': 'No file selected'}), 400
        
        if file and allowed_file(file.filename):
            # Save the uploaded file
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            # Get additional form data (optional)
            crop_type = request.form.get('crop_type', 'Unknown')
            
            # Predict disease
            try:
                result_tuple = model_prediction(filepath)
                if isinstance(result_tuple, (tuple, list)) and len(result_tuple) >= 2:
                    result_index, confidence = int(result_tuple[0]), float(result_tuple[1])
                else:
                    result_index = int(result_tuple)
                    confidence = 0.85  # Default confidence if not provided
                
                disease_name = class_names[result_index]
                confidence_percent = confidence * 100 if confidence else 85.0
                
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)}), 500
            
            # Treatment recommendations
            treatment_recommendations = {
                'Apple___Apple_scab': {
                    'chemical': 'Apply fungicides like captan or myclobutanil',
                    'organic': 'Use sulfur or copper-based fungicides',
                    'prevention': 'Remove infected leaves and practice good sanitation'
                },
                'Tomato___Early_blight': {
                    'chemical': 'Apply chlorothalonil or mancozeb',
                    'organic': 'Use copper fungicides or neem oil',
                    'prevention': 'Rotate crops and ensure proper spacing'
                },
                'Potato___Early_blight': {
                    'chemical': 'Apply chlorothalonil or mancozeb',
                    'organic': 'Use copper fungicides or neem oil',
                    'prevention': 'Rotate crops and ensure proper spacing'
                },
                'Potato___Late_blight': {
                    'chemical': 'Apply metalaxyl or mancozeb',
                    'organic': 'Use copper-based fungicides',
                    'prevention': 'Destroy infected plants and use resistant varieties'
                },
                'Tomato___Late_blight': {
                    'chemical': 'Apply metalaxyl or mancozeb',
                    'organic': 'Use copper-based fungicides',
                    'prevention': 'Destroy infected plants and use resistant varieties'
                },
                'Apple___Black_rot': {
                    'chemical': 'Apply fungicides containing thiophanate-methyl',
                    'organic': 'Use sulfur-based fungicides',
                    'prevention': 'Prune infected branches and remove fallen fruit'
                },
                'Grape___Black_rot': {
                    'chemical': 'Apply mancozeb or captan',
                    'organic': 'Use copper or sulfur fungicides',
                    'prevention': 'Remove infected plant parts and improve air circulation'
                }
            }
            
            # Get treatment or default
            treatment = treatment_recommendations.get(disease_name, {
                'chemical': 'Consult agricultural expert for specific treatment',
                'organic': 'Use general organic fungicides and improve plant health',
                'prevention': 'Maintain good farming practices, proper watering, and crop rotation'
            })
            
            # Return JSON response
            return jsonify({
                'success': True,
                'disease': disease_name.replace('___', ' ').replace('_', ' '),
                'disease_code': disease_name,
                'confidence': round(confidence_percent, 2),
                'crop_type': crop_type,
                'treatment': treatment,
                'image_url': f'http://127.0.0.1:5000/static/uploads/{filename}'
            })
        else:
            return jsonify({'success': False, 'error': 'Invalid file type. Only PNG, JPG, JPEG allowed.'}), 400
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/chat', methods=['POST'])
def api_chat():
    """
    API endpoint for FarmBot chat using Google Gemini.
    Accepts user message and returns AI response.
    """
    try:
        data = request.get_json()
        user_message = data.get('message', '').strip()
        
        if not user_message:
            return jsonify({'success': False, 'error': 'Message is required'}), 400
        
        # Import requests for API call
        try:
            import requests
        except ImportError:
            return jsonify({'success': False, 'error': 'Requests library not installed. Run: pip install requests'}), 500
        
        system_prompt = """You are FarmBot, an experienced virtual farming assistant with 20+ years of agricultural experience. You specialize in:

CROPS: Rice, Wheat, Corn, Vegetables, Fruits, Pulses, Oilseeds
REGIONS: Knowledge of farming practices in India, US, Europe, and global techniques
SEASONS: Kharif, Rabi, Zaid seasons and appropriate crops
SOIL TYPES: Clay, Sandy, Loamy soil management
ORGANIC FARMING: Natural pest control, composting, sustainable practices
MODERN TECH: Drones, IoT, precision farming

Guidelines:
- Be practical and solution-oriented
- Use simple language understandable by farmers
- Suggest local solutions when possible
- Mention approximate costs if relevant
- Warn about potential risks
- Recommend government schemes if applicable
- Always prioritize sustainable practices
- Keep responses concise and actionable

Respond as a friendly, experienced farmer helping a fellow farmer."""
        
        payload = {
            "contents": [{
                "parts": [{
                    "text": f"{system_prompt}\n\nFarmer's question: {user_message}"
                }]
            }],
            "generationConfig": {
                "temperature": 0.7,
                "topK": 40,
                "topP": 0.95,
                "maxOutputTokens": 1024,
            }
        }
        # Prefer using the official google.generativeai client if available
        try:
            import google.generativeai as genai
            try:
                genai.configure(api_key=GEMINI_API_KEY)
                # Use a simple generation call via the client library.
                prompt = f"{system_prompt}\n\nFarmer's question: {user_message}"
                # The client's API surface can vary across versions; the user-provided
                # snippet uses GenerativeModel and generate_content, so we attempt that
                # and fall back gracefully if the library raises.
                try:
                    model = genai.GenerativeModel('gemini-pro')
                    gen_resp = model.generate_content(prompt)
                    # Try common response attribute names
                    ai_text = getattr(gen_resp, 'text', None) or getattr(gen_resp, 'output', None) or str(gen_resp)
                    if ai_text:
                        app.logger.info('Responded via google.generativeai client')
                        return jsonify({'success': True, 'response': ai_text})
                except Exception as e:
                    app.logger.warning(f'google.generativeai client present but failed: {e}')
            except Exception as e:
                app.logger.warning(f'Failed to configure google.generativeai client: {e}')
        except Exception:
            # client not installed; continue to requests-based implementation
            pass
        
        # Try models with v1 API (most stable)
        # Updated model list - gemini-1.5-pro was deprecated, using current models
        # Model configurations: (model_name, api_version)
        # Note: v1 is the preferred, stable API. Some models may not support v1beta generateContent.
        model_configs = [
            ('gemini-pro', 'v1'),           # Most stable, widely available
            ('gemini-1.5-flash', 'v1'),     # Fast model
        ]
        
        last_error = None
        
        for model_name, api_version in model_configs:
            try:
                model_url = f"https://generativelanguage.googleapis.com/{api_version}/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
                app.logger.info(f"Trying model: {model_name} with API version: {api_version}")
                
                response = requests.post(model_url, json=payload, timeout=30)
                
                # Check if request was successful
                if response.status_code == 200:
                    data = response.json()
                    
                    if data.get('candidates') and len(data['candidates']) > 0:
                        content = data['candidates'][0].get('content', {})
                        parts = content.get('parts', [])
                        if parts and len(parts) > 0:
                            ai_response = parts[0].get('text', '')
                            app.logger.info(f"Successfully got response from {model_name} using {api_version}")
                            return jsonify({
                                'success': True,
                                'response': ai_response
                            })
                
                # If we get here, there was an error
                try:
                    error_data = response.json()
                    error_info = error_data.get('error', {})
                    error_msg = error_info.get('message', f'HTTP {response.status_code}')
                    last_error = f'API Error ({model_name} [{api_version}]): {error_msg}'
                    app.logger.warning(f"Model {model_name} with {api_version} failed: {error_msg}")
                    
                    # Log full error for debugging
                    app.logger.warning(f"Full error response: {error_data}")
                    
                    # If it's a 404 or 400 (model not found), try next model
                    if response.status_code in [404, 400]:
                        continue  # Try next model/API version combination
                    else:
                        # For authentication errors (401, 403), return immediately
                        if response.status_code in [401, 403]:
                            return jsonify({
                                'success': False,
                                'error': f'Authentication error: {error_msg}. Please check your API key.'
                            }), response.status_code
                        # For other errors, try next model
                        continue
                            
                except ValueError:
                    # Response is not JSON
                    last_error = f'API Error ({model_name} [{api_version}]): HTTP {response.status_code} - {response.text[:200]}'
                    app.logger.warning(f"Model {model_name} with {api_version} failed with non-JSON response: {response.text[:500]}")
                    if response.status_code in [404, 400]:
                        continue  # Try next model/API version
                    else:
                        continue
                            
            except requests.exceptions.RequestException as e:
                last_error = f'Connection error ({model_name} [{api_version}]): {str(e)}'
                app.logger.warning(f"Model {model_name} with {api_version} connection error: {str(e)}")
                # Continue to next model/API version
                continue
        
        # If all models failed, attempt a lightweight diagnostic: List available models
        try:
            list_url = f"https://generativelanguage.googleapis.com/v1/models?key={GEMINI_API_KEY}"
            app.logger.info('Attempting ListModels diagnostic')
            list_resp = requests.get(list_url, timeout=10)
            if list_resp.status_code == 200:
                models_data = list_resp.json()
                model_names = [m.get('name') or m.get('model') or str(m) for m in models_data.get('models', [])]
                diag = {
                    'available_models_sample': model_names[:10],
                    'note': 'Call ListModels to see full list. If expected models (e.g. gemini-pro) are missing, check API key/project access.'
                }
                app.logger.info(f'ListModels returned {len(model_names)} models')
            else:
                diag = {'list_models_error': f'HTTP {list_resp.status_code}: {list_resp.text[:300]}'}
        except Exception as e:
            diag = {'list_models_exception': str(e)}

        # If fallback is disabled, return the diagnostic error immediately
        if not FALLBACK_CHAT:
            return jsonify({
                'success': False,
                'error': last_error or 'All models failed. Please check your API key and internet connection.',
                'diagnostic': diag
            }), 500

        # As a last-resort, construct a heuristic fallback reply so the frontend
        # chat widget can show something useful. The reply is intentionally
        # conservative and labeled as a fallback.
        try:
            msg = (user_message or '').lower()

            def contains_any(text, keywords):
                return any(k in text for k in keywords)

            fallback_parts = []
            fallback_parts.append("FarmBot is temporarily unable to reach the external AI service.")
            if FALLBACK_DETAIL == 'detailed':
                fallback_parts.append("Below is cautious, practical guidance based on common symptoms. This is an automated fallback and may be approximate.")
            else:
                fallback_parts.append("Here is a short, practical suggestion (fallback):")

            # Keyword-based rules (extend as needed)
            if contains_any(msg, ['tomato', 'tomatoes']):
                if contains_any(msg, ['blight', 'early blight', 'late blight', 'spot', 'brown']):
                    fallback_parts.append("Likely leaf-spot/blight symptoms on tomato: remove infected tissue, improve airflow, avoid overhead irrigation; consider copper-based or neem treatments and consult local extension for fungicide options.")
                elif contains_any(msg, ['mosaic', 'mottle', 'mosaic virus', 'mosaic-virus']):
                    fallback_parts.append("Symptoms sound viral (mosaic): isolate infected plants, remove severely affected material, and control insect vectors; viral infections usually require cultural controls.")
                else:
                    fallback_parts.append("For tomatoes: check for spots, yellowing, and pests; maintain spacing and monitor moisture.")

            elif contains_any(msg, ['potato']):
                if contains_any(msg, ['late blight', 'phytophthora', 'brown']):
                    fallback_parts.append("Late blight-like signs: report local alerts, remove infected plants, and use recommended fungicides; consult local extension immediately.")
                else:
                    fallback_parts.append("For potatoes: improve drainage, rotate crops, and inspect tubers and leaves regularly.")

            elif contains_any(msg, ['apple']):
                fallback_parts.append("Apple issues (scab/rot): prune, remove fallen fruit, and consider appropriate fungicide timing in consultation with local guidance.")

            elif contains_any(msg, ['soil', 'ph']):
                fallback_parts.append("Soil pH guidance: many garden crops prefer pH 6.0–7.0. Use lime to raise pH or sulfur to lower it; confirm with a soil test before large amendments.")

            elif contains_any(msg, ['mite', 'spider', 'spider-mite']):
                fallback_parts.append("Spider mites: look for fine webbing and stippling; increase humidity, spray with water or miticides, and remove heavily infested leaves.")

            else:
                fallback_parts.append("Start by describing visible symptoms (spots, yellowing, wilting), recent weather, and soil moisture. Good sanitation and crop rotation prevent many issues.")

            if FALLBACK_DETAIL == 'detailed':
                fallback_parts.append("If you can, upload a photo for a more accurate diagnosis — image-based prediction is preferred when available.")

            fallback_parts.append('\n(Technical diagnostic attached.)')
            fallback_text = ' '.join(fallback_parts)

            app.logger.info('Returning fallback chat response (external AI unavailable)')
            return jsonify({
                'success': True,
                'response': fallback_text,
                'fallback': True,
                'diagnostic': diag
            })
        except Exception as e:
            app.logger.error(f'Fallback response construction failed: {e}')
            return jsonify({
                'success': False,
                'error': last_error or 'All models failed. Please check your API key and internet connection.',
                'diagnostic': diag
            }), 500
        
    except Exception as e:
        app.logger.error(f"Server error in api_chat: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'Server error: {str(e)}'
        }), 500


@app.route('/api/translate', methods=['POST'])
def api_translate():
    """Translate text between English and Kannada.

    This endpoint attempts to use the `googletrans` library if installed. If
    the library isn't available it returns the original text with an
    informational message so the client can gracefully degrade.
    Request JSON: { text: str, target: 'en'|'kn' }
    Response JSON: { success: bool, translated: str, note?: str }
    """
    try:
        data = request.get_json(force=True)
        text = data.get('text', '')
        target = data.get('target', 'en')

        if not text:
            return jsonify({'success': False, 'error': 'No text provided'}), 400

        # Try googletrans (optional dependency)
        try:
            from googletrans import Translator
            translator = Translator()
            dest = 'en' if target.startswith('en') else 'kn'
            trans = translator.translate(text, dest=dest)
            return jsonify({'success': True, 'translated': trans.text})
        except Exception as e:
            app.logger.info(f'googletrans not available or failed: {e}')

        # As a fallback, we can attempt to use the existing Gemini client (if available)
        try:
            import google.generativeai as genai
            genai.configure(api_key=GEMINI_API_KEY)
            # Craft a short prompt for translation
            if target.startswith('kn'):
                prompt = f"Translate the following English text to Kannada:\n\n{text}\n\nTranslate only the translated text."
            else:
                prompt = f"Translate the following Kannada text to English:\n\n{text}\n\nTranslate only the translated text."

            # Use simple HTTP fallback via requests if the client isn't usable
            try:
                model = genai.GenerativeModel('gemini-pro')
                gen_resp = model.generate_content(prompt)
                ai_text = getattr(gen_resp, 'text', None) or str(gen_resp)
                return jsonify({'success': True, 'translated': ai_text})
            except Exception as e:
                app.logger.info(f'genai translate path failed: {e}')
        except Exception:
            # client not available — continue to final fallback
            pass

        # Last-resort: return original text and a note explaining why translation isn't available
        note = 'Translation service not available on server. Install "googletrans" or set up a translator.'
        return jsonify({'success': True, 'translated': text, 'note': note})

    except Exception as e:
        app.logger.error(f'Error in api_translate: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == '__main__':
    # Allow overriding debug and port via environment variables. Default to
    # debug=False to avoid the reloader which can make background runs flaky
    # when started from external scripts.
    import os
    debug = os.environ.get('APP_DEBUG', 'False').lower() in ('1', 'true', 'yes')
    port = int(os.environ.get('APP_PORT', 5000))
    # disable reloader to keep the process single-shot under automation
    # Allow external connections by binding to 0.0.0.0
    # Change to '127.0.0.1' if you only want local access
    app.run(host='0.0.0.0', port=port, debug=debug, use_reloader=False)