import cv2
import numpy as np
import ctypes
import time
from collections import deque

# Use Windows API directly for ultra-fast mouse movement (much faster than pyautogui)
user32 = ctypes.windll.user32

def move_mouse_instant(x, y):
    """Move mouse instantly using Windows API (faster than pyautogui)"""
    user32.SetCursorPos(int(x), int(y))

class SmoothTracker:
    """Advanced smoothing with velocity prediction for perfect coordination"""
    
    def __init__(self, alpha=0.28, velocity_alpha=0.35, prediction_strength=0.15):
        self.alpha = alpha  # Position smoothing
        self.velocity_alpha = velocity_alpha  # Velocity smoothing
        self.prediction_strength = prediction_strength  # Prediction ahead
        
        self.smoothed_x = 0.0
        self.smoothed_y = 0.0
        self.velocity_x = 0.0
        self.velocity_y = 0.0
        self.last_time = time.time()
        self.last_raw_x = None
        self.last_raw_y = None
    
    def update(self, raw_x, raw_y):
        """Update with new position and return smoothed coordinates"""
        current_time = time.time()
        dt = current_time - self.last_time
        
        if self.last_raw_x is None:
            self.smoothed_x = raw_x
            self.smoothed_y = raw_y
            self.last_raw_x = raw_x
            self.last_raw_y = raw_y
            self.last_time = current_time
            return raw_x, raw_y
        
        # Calculate and smooth velocity
        if dt > 0 and dt < 0.1:
            raw_velocity_x = (raw_x - self.last_raw_x) / dt
            raw_velocity_y = (raw_y - self.last_raw_y) / dt
            
            self.velocity_x = self.velocity_alpha * raw_velocity_x + (1 - self.velocity_alpha) * self.velocity_x
            self.velocity_y = self.velocity_alpha * raw_velocity_y + (1 - self.velocity_alpha) * self.velocity_y
            
            # Outlier rejection
            distance = np.sqrt((raw_x - self.smoothed_x)**2 + (raw_y - self.smoothed_y)**2)
            if distance > 300:  # Too large jump
                self.last_time = current_time
                return self.smoothed_x, self.smoothed_y
        else:
            self.velocity_x = 0.0
            self.velocity_y = 0.0
        
        # Smooth position
        self.smoothed_x = self.alpha * raw_x + (1 - self.alpha) * self.smoothed_x
        self.smoothed_y = self.alpha * raw_y + (1 - self.alpha) * self.smoothed_y
        
        # Add velocity prediction for better tracking
        if dt > 0 and dt < 0.1:
            prediction_x = self.smoothed_x + self.velocity_x * dt * self.prediction_strength
            prediction_y = self.smoothed_y + self.velocity_y * dt * self.prediction_strength
            final_x = 0.7 * self.smoothed_x + 0.3 * prediction_x
            final_y = 0.7 * self.smoothed_y + 0.3 * prediction_y
        else:
            final_x = self.smoothed_x
            final_y = self.smoothed_y
        
        self.last_raw_x = raw_x
        self.last_raw_y = raw_y
        self.last_time = current_time
        
        return final_x, final_y

def detect_hand_fast(frame_small):
    """Ultra-fast hand detection using simple color thresholding"""
    hsv = cv2.cvtColor(frame_small, cv2.COLOR_BGR2HSV)
    
    # Broader skin color range for faster detection
    lower_skin = np.array([0, 10, 50], dtype=np.uint8)
    upper_skin = np.array([30, 255, 255], dtype=np.uint8)
    
    mask = cv2.inRange(hsv, lower_skin, upper_skin)
    
    lower_skin2 = np.array([160, 10, 50], dtype=np.uint8)
    upper_skin2 = np.array([180, 255, 255], dtype=np.uint8)
    mask2 = cv2.inRange(hsv, lower_skin2, upper_skin2)
    mask = cv2.bitwise_or(mask, mask2)
    
    # Single morphological operation
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    
    # Find contours - simplified
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if contours and len(contours) > 0:
        hand_contour = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(hand_contour)
        
        if area > 200:
            x, y, w, h = cv2.boundingRect(hand_contour)
            return (x, y, w, h), hand_contour, mask
    
    return None, None, mask

def find_tip_fast(hand_contour):
    """Get topmost point (fingertip) - fastest method"""
    if hand_contour is None:
        return None
    
    # Just get the topmost point - no complex calculations
    topmost = tuple(hand_contour[hand_contour[:, :, 1].argmin()][0])
    return topmost

# Initialize camera
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)  # Better resolution for accuracy
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
cap.set(cv2.CAP_PROP_FPS, 30)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimize buffer lag

# Get screen dimensions using Windows API
screen_w = user32.GetSystemMetrics(0)  # SM_CXSCREEN
screen_h = user32.GetSystemMetrics(1)  # SM_CYSCREEN

# Initialize advanced smooth tracker
tracker = SmoothTracker(alpha=0.28, velocity_alpha=0.35, prediction_strength=0.15)

frame_count = 0
last_mouse_x = None
last_mouse_y = None
deadzone_sq = 9  # Squared deadzone (9 = 3 pixels) - filter tiny jitter

print("Hand Gesture Pointer (Optimized - Smooth & Responsive)")
print("Press ESC to exit")
print(f"Screen: {screen_w}x{screen_h}")

while True:
    ret, frame = cap.read()
    if not ret:
        break
    
    frame = cv2.flip(frame, 1)
    frame_h, frame_w = frame.shape[:2]
    frame_count += 1
    
    # Detect hand on EVERY frame for maximum responsiveness
    hand_box, hand_contour, mask = detect_hand_fast(frame)
    
    if hand_box is not None and hand_contour is not None:
        x, y, w, h = hand_box
        
        # Draw box
        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 1)
        
        # Get fingertip
        tip = find_tip_fast(hand_contour)
        
        if tip:
            tip_x, tip_y = tip
            cv2.circle(frame, (tip_x, tip_y), 5, (0, 0, 255), -1)
            
            # Map to screen coordinates
            screen_x = (tip_x / frame_w) * screen_w
            screen_y = (tip_y / frame_h) * screen_h
            screen_x = max(0, min(screen_x, screen_w - 1))
            screen_y = max(0, min(screen_y, screen_h - 1))
            
            # Apply advanced smoothing with velocity prediction
            smooth_x, smooth_y = tracker.update(screen_x, screen_y)
            
            # Convert to integers
            mouse_x = int(smooth_x)
            mouse_y = int(smooth_y)
            
            # Check if movement is significant (use squared distance for speed - no sqrt needed)
            if last_mouse_x is not None and last_mouse_y is not None:
                dx = mouse_x - last_mouse_x
                dy = mouse_y - last_mouse_y
                distance_sq = dx * dx + dy * dy
                
                if distance_sq > deadzone_sq:
                    # CRITICAL: Use Windows API directly - instant movement, zero lag
                    move_mouse_instant(mouse_x, mouse_y)
                    last_mouse_x = mouse_x
                    last_mouse_y = mouse_y
            else:
                # First detection - move immediately
                move_mouse_instant(mouse_x, mouse_y)
                last_mouse_x = mouse_x
                last_mouse_y = mouse_y
    
    # Minimal text display
    cv2.putText(frame, 'ESC to exit', (5, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    
    cv2.imshow('Pointer Control', frame)
    
    if cv2.waitKey(1) & 0xFF == 27:
        break

cap.release()
cv2.destroyAllWindows()

