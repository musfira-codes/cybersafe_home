const tempCtx = document.getElementById('tempChart').getContext('2d');
const gasCtx = document.getElementById('gasChart').getContext('2d');

const tempChart = new Chart(tempCtx, {
    type: 'line',
    data: { labels: [], datasets: [{ label: 'Temp (°C)', data: [], borderColor: '#38bdf8', tension: 0.3 }] },
    options: { responsive: true, scales: { y: { beginAtZero: false } } }
});

const gasChart = new Chart(gasCtx, {
    type: 'line',
    data: { labels: [], datasets: [{ label: 'Gas (ppm)', data: [], borderColor: '#f59e0b', tension: 0.3 }] },
    options: { responsive: true, scales: { y: { beginAtZero: true } } }
});

const buzzer = document.getElementById('buzzerAudio');
const alertBanner = document.getElementById('alertBanner');
const alertText = document.getElementById('alertText');

let webcamStream = null;
let manualWebcam = false;

async function startWebcam() {
    const video = document.getElementById('webcamFeed');
    const idle = document.getElementById('cameraIdle');
    if (!video || !idle) return;

    if (!webcamStream) {
        try {
            webcamStream = await navigator.mediaDevices.getUserMedia({ video: true });
            video.srcObject = webcamStream;
        } catch (err) {
            console.error('Webcam access denied:', err);
            idle.innerText = 'Camera permission denied or no webcam found.';
            return;
        }
    }
    video.classList.remove('hidden');
    idle.classList.add('hidden');
}

function stopWebcam() {
    const video = document.getElementById('webcamFeed');
    const idle = document.getElementById('cameraIdle');
    if (!video || !idle) return;

    if (webcamStream) {
        webcamStream.getTracks().forEach(track => track.stop());
        webcamStream = null;
    }
    video.classList.add('hidden');
    idle.classList.remove('hidden');
}

function toggleWebcam() {
    if (webcamStream) {
        manualWebcam = false;
        stopWebcam();
    } else {
        manualWebcam = true;
        startWebcam();
    }
}

function triggerAlarm(msg) {
    alertText.innerText = msg;
    alertBanner.classList.remove('hidden');
    buzzer.play().catch(() => {});
}

function stopBuzzer() {
    buzzer.pause();
    buzzer.currentTime = 0;
    alertBanner.classList.add('hidden');
}

async function fetchLiveData() {
    try {
        const res = await fetch('/api/live-data');
        const data = await res.json();
        const s = data.sensor;
        const st = data.state;

        // Update cards
        document.getElementById('tempVal').innerText = s.temperature + ' °C';
        document.getElementById('gasVal').innerText = s.gas_level + ' ppm';
        document.getElementById('motionVal').innerText = s.pir_motion == 1 ? 'MOTION DETECTED' : 'No Motion';
        document.getElementById('doorVal').innerText = s.door_status;

        // Device states & Modes
        document.getElementById('lightStatus').innerText = st.light;
        document.getElementById('fanStatus').innerText = st.fan;
        document.getElementById('lockStatus').innerText = st.smart_lock;

        ['HOME', 'AWAY', 'NIGHT'].forEach(m => {
            document.getElementById('mode' + m).classList.toggle('active-mode', st.security_mode === m);
        });

        // Motion & Webcam handling
        if (s.pir_motion == 1) {
            document.getElementById('motionCard').classList.add('danger-card');
            startWebcam();
            if (st.security_mode === 'AWAY') {
                triggerAlarm('INTRUSION: Motion detected in AWAY Mode!');
            }
        } else {
            document.getElementById('motionCard').classList.remove('danger-card');
            if (!manualWebcam) {
                stopWebcam();
            }
        }
        // Door Open Alert in AWAY or NIGHT mode
            if ((st.security_mode === 'AWAY' || st.security_mode === 'NIGHT') && s.door_status === 'OPEN') {
                triggerAlarm('SECURITY BREACH: Door opened in ' + st.security_mode + ' Mode!');
        }


        // Gas alert
                // Extreme Temperature alert (<= 5°C ya >= 45°C)
        const tempCard = document.getElementById('tempVal').parentElement;
        if (s.temperature <= 5 || s.temperature >= 45) {
            tempCard.classList.add('danger-card');
            triggerAlarm('EXTREME TEMPERATURE ALERT: ' + s.temperature + ' °C!');
        } else {
            tempCard.classList.remove('danger-card');
        }

        if (s.gas_level > 400) {
            document.getElementById('gasCard').classList.add('danger-card');
            triggerAlarm('HIGH GAS/SMOKE DETECTED: ' + s.gas_level + ' ppm!');
        } else {
            document.getElementById('gasCard').classList.remove('danger-card');
        }

        // Update charts
        tempChart.data.labels = data.history.map(h => h.timestamp.split(' ')[1]);
        tempChart.data.datasets[0].data = data.history.map(h => h.temperature);
        tempChart.update();

        gasChart.data.labels = data.history.map(h => h.timestamp.split(' ')[1]);
        gasChart.data.datasets[0].data = data.history.map(h => h.gas_level);
        gasChart.update();
    } catch (err) {
        console.error('Error fetching live data:', err);
    }
}

async function controlDevice(device, value) {
    let payload = { device, value };

    if (device === 'smart_lock' && value === 'UNLOCKED') {
        const pin = prompt('Enter 4-digit Smart Lock PIN (Default: 1234):');
        if (pin === null) return; // User clicked Cancel
        payload.pin = pin;
    }

    const res = await fetch('/api/control', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    const result = await res.json();
    const msgEl = document.getElementById('controlMsg');
    if (res.ok) {
        msgEl.innerText = `Updated ${device.toUpperCase()} to ${value}`;
        fetchLiveData();
    } else {
        msgEl.innerText = result.error || 'Permission denied';
        alert(result.error || 'Permission denied');
    }
}


function setMode(mode) {
    controlDevice('security_mode', mode);
}

async function triggerSOS() {
    await fetch('/api/sos', { method: 'POST' });
    triggerAlarm('EMERGENCY SOS TRIGGERED!');
}

async function simulateAttack(type) {
    const res = await fetch('/api/simulate-attack', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ type })
    });
    const result = await res.json();
    alert(result.message || result.error);
}

setInterval(fetchLiveData, 3000);
fetchLiveData();
