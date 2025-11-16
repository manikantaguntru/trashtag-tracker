// Main JavaScript for TrashTag Tracker

document.addEventListener('DOMContentLoaded', function() {
    console.log('TrashTag Tracker loaded successfully');
});

// Image comparison slider
function initImageComparison(elementId) {
    const container = document.getElementById(elementId);
    if (!container) return;
    
    const img = container.querySelector('img');
    const slider = document.createElement('div');
    slider.className = 'comparison-slider';
    
    const handle = document.createElement('div');
    handle.className = 'comparison-handle';
    
    slider.appendChild(handle);
    container.appendChild(slider);
    
    let isActive = false;
    
    handle.addEventListener('mousedown', () => isActive = true);
    document.addEventListener('mouseup', () => isActive = false);
    
    document.addEventListener('mousemove', (e) => {
        if (!isActive) return;
        
        const rect = container.getBoundingClientRect();
        let x = e.clientX - rect.left;
        
        if (x < 0) x = 0;
        if (x > rect.width) x = rect.width;
        
        const percentage = (x / rect.width) * 100;
        slider.style.left = percentage + '%';
    });
}

// Impact calculator
function calculateEnvironmentalImpact(trashBags, plasticWeight) {
    const coSaved = trashBags * 2.5; // kg CO2 per bag
    const plasticReduced = plasticWeight * 0.8;
    const points = Math.floor((trashBags * 10) + (plasticWeight * 5));
    
    return {
        co2Saved: coSaved.toFixed(2),
        plasticReduced: plasticReduced.toFixed(2),
        points: points
    };
}

// Real-time stats update
async function updateStats() {
    try {
        const response = await fetch('/api/stats');
        const data = await response.json();
        
        document.getElementById('total-users').textContent = data.total_users;
        document.getElementById('total-cleanups').textContent = data.total_cleanups;
        document.getElementById('total-bags').textContent = data.total_bags;
        document.getElementById('co2-saved').textContent = data.co2_saved + ' kg';
    } catch (error) {
        console.error('Error updating stats:', error);
    }
}

// Geolocation helper
function getCurrentLocation() {
    return new Promise((resolve, reject) => {
        if (!navigator.geolocation) {
            reject(new Error('Geolocation not supported'));
            return;
        }
        
        navigator.geolocation.getCurrentPosition(
            (position) => {
                resolve({
                    latitude: position.coords.latitude,
                    longitude: position.coords.longitude
                });
            },
            (error) => reject(error)
        );
    });
}

// Photo upload with preview
function setupPhotoUpload(fileInputId, previewId) {
    const fileInput = document.getElementById(fileInputId);
    const preview = document.getElementById(previewId);
    
    if (!fileInput) return;
    
    fileInput.addEventListener('change', function(e) {
        const file = e.target.files[0];
        if (!file) return;
        
        const reader = new FileReader();
        reader.onload = function(event) {
            if (preview) {
                preview.src = event.target.result;
            }
        };
        reader.readAsDataURL(file);
    });
}

// Achievement notification
function showAchievementNotification(badgeName, icon) {
    const notification = document.createElement('div');
    notification.className = 'achievement-notification';
    notification.innerHTML = `
        <div class="achievement-content">
            <span class="achievement-icon">${icon}</span>
            <div>
                <h4>Achievement Unlocked!</h4>
                <p>${badgeName}</p>
            </div>
        </div>
    `;
    
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.classList.add('show');
    }, 100);
    
    setTimeout(() => {
        notification.classList.remove('show');
        setTimeout(() => notification.remove(), 300);
    }, 3000);
}

// Format numbers with commas
function formatNumber(num) {
    return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

// Debounce helper
function debounce(func, delay) {
    let timeoutId;
    return function(...args) {
        clearTimeout(timeoutId);
        timeoutId = setTimeout(() => func.apply(this, args), delay);
    };
}

// Update stats every 30 seconds
setInterval(updateStats, 30000);