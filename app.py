from flask import Flask, render_template, request, jsonify, Response, stream_with_context
import threading
import time
import schedule
from datetime import datetime
import logging
import queue
import json
import os

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

_sse_clients = [] 
_sse_lock = threading.Lock()

schedule_data = {}
SCHEDULE_FILE = 'alarms.json'

def load_schedule():
    global schedule_data
    if os.path.exists(SCHEDULE_FILE):
        try:
            with open(SCHEDULE_FILE, 'r') as f:
                schedule_data = json.load(f)
            logging.info(f"Loaded {len(schedule_data)} alarms from {SCHEDULE_FILE}")
        except Exception as e:
            logging.error(f"Error loading schedule: {e}")
            schedule_data = {}
    else:
        schedule_data = {}
        logging.info("No existing alarm file found, starting fresh")

# Save alarms to file
def save_schedule():
    try:
        with open(SCHEDULE_FILE, 'w') as f:
            json.dump(schedule_data, f, indent=2)
        logging.info(f"Saved {len(schedule_data)} alarms to {SCHEDULE_FILE}")
    except Exception as e:
        logging.error(f"Error saving schedule: {e}")

# ---- Routes ----
@app.route('/')
def index():
    return render_template('indext.html')  

@app.route('/alarm')
def alarm_page():
    return render_template('alarm.html')

@app.route('/setting')
def setting_page():
    return render_template('setting.html')

@app.route('/world-clock')
def world_clock_page():
    return render_template('world_clock.html')

@app.route('/calendar')
def calendar_page():
    return render_template('calendar.html')

@app.route('/timer')
def timer_page():
    return render_template('timer.html')

# ---- Scheduling helpers ----
def get_current_day():
    days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    return days[datetime.now().weekday()]

def should_run_today(days_str):
    if not days_str:
        return False
    if 'Everyday' in days_str:
        return True
    current_day = get_current_day()
    return current_day in [d.strip() for d in days_str.split(',') if d.strip()]

def ring_alarm(time_key_or_task, maybe_task=None):
    """
    ring_alarm can be called with (time_key, task) when scheduled,
    or with a single task string when manually triggered.
    """
    if maybe_task is None:
        time_key = None
        task = str(time_key_or_task)
    else:
        time_key = str(time_key_or_task)
        task = str(maybe_task)

    msg = f"ALARM: '{task}' at {datetime.now().strftime('%H:%M:%S')}"
    logging.info(msg)
    print(msg)
    
    payload = {'task': task}
    if time_key:
        payload['time_key'] = time_key
        try:
            cfg = schedule_data.get(time_key)
            if cfg:
                if cfg.get('sound'):
                    payload['sound'] = cfg.get('sound')
                if cfg.get('duration'):
                    payload['duration'] = int(cfg.get('duration'))
        except Exception:
            pass

    text = json.dumps(payload)

    with _sse_lock:
        for q in list(_sse_clients):
            try:
                q.put(text)
            except Exception:
                pass
        logging.info(f"ring_alarm: pushed to {len(_sse_clients)} SSE clients")

def init_schedule():
    """Clear existing schedule and schedule enabled tasks for today."""
    schedule.clear()
    logging.info(f"Initializing schedule for {get_current_day()}")
    any_scheduled = False
    
    for time_key, data in schedule_data.items():
        try:
            if data.get('enabled') and should_run_today(data.get('days')):
                sched_time = time_key
                if sched_time:
                    schedule.every().day.at(sched_time).do(ring_alarm, time_key, data.get('task'))
                    logging.info(f"Scheduled {data.get('task')} at {sched_time}")
                    any_scheduled = True
        except Exception as e:
            logging.error(f"Failed to schedule item {data}: {e}")

    if not any_scheduled:
        logging.info("No tasks scheduled for today.")

    if not any(t.name == 'SchedulerThread' for t in threading.enumerate()):
        t = threading.Thread(target=run_scheduler, name='SchedulerThread', daemon=True)
        t.start()
        logging.info('Scheduler thread started')

@app.route('/schedule', methods=['GET', 'POST'])
def manage_schedule():
    if request.method == 'POST':
        try:
            updates = request.get_json(force=True)
            for time_key, values in (updates or {}).items():
                if time_key in schedule_data and isinstance(values, dict):
                    schedule_data[time_key].update(values)
            init_schedule()
            save_schedule() 
            return jsonify({'status': 'updated'})
        except Exception as e:
            logging.error(f"Update error: {e}")
            return jsonify({'status': 'error', 'message': str(e)}), 400
    return jsonify(schedule_data)

@app.route('/upload_sound', methods=['POST'])
def upload_sound():
    """Accept a multipart/form-data upload with field 'file' and save to static/uploads."""
    try:
        if 'file' not in request.files:
            return jsonify({'status': 'error', 'message': 'no file'}), 400
        f = request.files['file']
        filename = f.filename
        if not filename:
            return jsonify({'status': 'error', 'message': 'invalid filename'}), 400
        
        upload_dir = os.path.join(app.root_path, 'static', 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        safe_name = filename.replace('..', '').replace('/', '').replace('\\', '')
        dest = os.path.join(upload_dir, safe_name)
        f.save(dest)
        url = '/static/uploads/' + safe_name
        return jsonify({'status': 'ok', 'filename': safe_name, 'url': url})
    except Exception as e:
        logging.error(f"upload_sound error: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/sounds')
def list_sounds():
    """Return list of available sound files (built-in and uploaded)."""
    sounds = []
    # built-in default
    default = '/static/alarm.mp3'
    if os.path.exists(os.path.join(app.root_path, 'static', 'alarm.mp3')):
        sounds.append({'name': 'default', 'url': default})
    
    upload_dir = os.path.join(app.root_path, 'static', 'uploads')
    if os.path.isdir(upload_dir):
        for fn in os.listdir(upload_dir):
            if fn.lower().endswith(('.mp3', '.wav', '.ogg', '.m4a')):
                sounds.append({'name': fn, 'url': '/static/uploads/' + fn})
    return jsonify({'sounds': sounds})

@app.route('/add_alarm', methods=['POST'])
def add_alarm():
    try:
        data = request.get_json(force=True)
        time_key = data.get('time')
        task = data.get('task', '').strip() or 'Alarm'
        days = data.get('days', '')
        enabled = bool(data.get('enabled', True))

        if not time_key:
            return jsonify({'status': 'error', 'message': 'time is required'}), 400

        try:
            hh_mm = time_key.strip()
            parts = hh_mm.split(':')
            if len(parts) != 2 or not all(p.isdigit() for p in parts):
                raise ValueError('invalid time format')
            hh = int(parts[0])
            mm = int(parts[1])
            if not (0 <= hh < 24 and 0 <= mm < 60):
                raise ValueError('invalid time value')
            time_key = f"{hh:02d}:{mm:02d}"
        except Exception as e:
            return jsonify({'status': 'error', 'message': f'invalid time: {e}'}), 400

        if time_key in schedule_data:
            return jsonify({'status': 'error', 'message': 'alarm already exists'}), 400

        ampm = 'am' if int(time_key.split(':')[0]) < 12 else 'pm'
        hh_display = int(time_key.split(':')[0]) % 12 or 12
        display_time = f"{hh_display:02d}:{time_key.split(':')[1]} {ampm}"

        sound = data.get('sound') if isinstance(data.get('sound'), str) and data.get('sound') else None
        duration = None
        if data.get('duration') is not None:
            try:
                mins = int(data.get('duration'))
                if mins > 0:
                    duration = mins * 60
                else:
                    duration = None
            except Exception:
                duration = None

        entry = {
            'time': display_time,
            'task': task,
            'days': days,
            'enabled': enabled
        }
        if sound:
            entry['sound'] = sound
        if duration:
            entry['duration'] = duration

        schedule_data[time_key] = entry
        init_schedule()
        save_schedule()  
        return jsonify({'status': 'added', 'time_key': time_key, 'entry': schedule_data[time_key]})
    except Exception as e:
        logging.error(f"add_alarm error: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/delete_alarm', methods=['POST'])
def delete_alarm():
    try:
        data = request.get_json(force=True)
        time_key = data.get('time_key')
        if not time_key or time_key not in schedule_data:
            return jsonify({'status': 'error', 'message': 'alarm not found'}), 400
        
        del schedule_data[time_key]
        init_schedule()
        save_schedule()  
        return jsonify({'status': 'deleted'})
    except Exception as e:
        logging.error(f"delete_alarm error: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

def run_scheduler():
    while True:
        try:
            schedule.run_pending()
        except Exception as e:
            logging.error(f"Scheduler run error: {e}")
        time.sleep(30)

@app.route('/stream')
def stream():
    """SSE stream endpoint. Each client gets a queue.Queue to receive messages."""
    q = queue.Queue()
    with _sse_lock:
        _sse_clients.append(q)
        logging.info(f"SSE client connected (total={len(_sse_clients)})")

    def gen():
        try:
            while True:
                msg = q.get()
                yield f"data: {msg}\n\n"
        except GeneratorExit:
            return
        finally:
            with _sse_lock:
                try:
                    _sse_clients.remove(q)
                except ValueError:
                    pass
                logging.info(f"SSE client disconnected (total={len(_sse_clients)})")

    return Response(stream_with_context(gen()), mimetype='text/event-stream')

@app.route('/trigger')
def manual_trigger():
    task = request.args.get('task')
    time_key = request.args.get('time_key')
    if not task:
        return jsonify({'status': 'error', 'message': 'task required'}), 400
    if time_key:
        ring_alarm(time_key, task)
    else:
        ring_alarm(task)
    return jsonify({'status': 'triggered', 'task': task, 'time_key': time_key})

@app.route('/debug/clients')
def debug_clients():
    with _sse_lock:
        count = len(_sse_clients)
    return jsonify({'sse_clients': count})



if __name__ == '__main__':
    load_schedule() 
    logging.info('Starting Flask app on http://127.0.0.1:5000')
    init_schedule()
    app.run(debug=True, use_reloader=False)