import asyncio
import platform
import pygame
import math
from datetime import datetime
# Try to import browser JS objects when running under Pyodide
try:
    from js import document, window  # type: ignore
except Exception:
    document = None
    window = None

pygame.init()
screen = pygame.display.set_mode((200, 200), pygame.SRCALPHA)
clock = pygame.time.Clock()
FPS = 1

def setup():
    global center, radius, alarm_set
    center = (100, 100)
    radius = 90
    alarm_set = None

def draw_clock():
    screen.fill((0, 0, 0, 0))  # Transparent background
    pygame.draw.circle(screen, (255, 100, 0, 100), center, radius, 2)  # Faint orange outline
    font = pygame.font.SysFont("Arial", 12)
    for i in range(12):
        angle = i * math.pi / 6 - math.pi / 2
        x = center[0] + int(radius * 0.75 * math.cos(angle))
        y = center[1] + int(radius * 0.75 * math.sin(angle))
        text = font.render(str(i + 1 if i != 0 else 12), True, (255, 100, 0))
        text_rect = text.get_rect(center=(x, y))
        screen.blit(text, text_rect)
    for i in range(12):
        angle = i * math.pi / 6 - math.pi / 2
        x = center[0] + int(radius * 0.9 * math.cos(angle))
        y = center[1] + int(radius * 0.9 * math.sin(angle))
        pygame.draw.line(screen, (255, 100, 0), center, (x, y), 2)

def update_clock():
    draw_clock()
    now = datetime.now()  # Local time (+07)
    hours = now.hour % 12 or 12
    minutes = now.minute
    seconds = now.second
    hour_angle = (hours + minutes / 60) * math.pi / 6 - math.pi / 2
    minute_angle = (minutes + seconds / 60) * math.pi / 30 - math.pi / 2
    second_angle = seconds * math.pi / 30 - math.pi / 2
    hour_x = center[0] + int(radius * 0.5 * math.cos(hour_angle))
    hour_y = center[1] + int(radius * 0.5 * math.sin(hour_angle))
    minute_x = center[0] + int(radius * 0.7 * math.cos(minute_angle))
    minute_y = center[1] + int(radius * 0.7 * math.sin(minute_angle))
    second_x = center[0] + int(radius * 0.85 * math.cos(second_angle))
    second_y = center[1] + int(radius * 0.85 * math.sin(second_angle))
    pygame.draw.line(screen, (255, 100, 0), center, (hour_x, hour_y), 3)
    pygame.draw.line(screen, (255, 100, 0), center, (minute_x, minute_y), 2)
    pygame.draw.line(screen, (255, 100, 0), center, (second_x, second_y), 1)
    pygame.display.flip()

def update_time_display():
    now = datetime.now()  # Local time (+07)
    hours = now.hour % 12 or 12
    minutes = now.minute
    seconds = now.second
    ampm = "AM" if now.hour < 12 else "PM"
    time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d} {ampm}"
    # If running in browser via Pyodide, update the DOM element
    if document is not None:
        try:
            el = document.getElementById("time-display")
            if el is not None:
                el.innerText = time_str
        except Exception:
            pass

def set_alarm():
    global alarm_set
    try:
        hour = int(document.getElementById("hour").value)
        minute = int(document.getElementById("minute").value)
        ampm = document.getElementById("ampm").value
        alarm_set = (hour, minute, ampm)
        # Notify user via browser alert if available, otherwise print
        msg = f"Alarm set for {hour:02d}:{minute:02d} {ampm}"
        if window is not None:
            try:
                window.alert(msg)
            except Exception:
                print(msg)
        else:
            print(msg)
    except Exception as e:
        if window is not None:
            try:
                window.alert(f"Error setting alarm: {str(e)}")
            except Exception:
                print(f"Error setting alarm: {e}")
        else:
            print(f"Error setting alarm: {e}")

def check_alarm():
    global alarm_set
    if alarm_set:
        now = datetime.now()
        current_hour = now.hour % 12 or 12
        current_minute = now.minute
        current_ampm = "AM" if now.hour < 12 else "PM"
        if (current_hour == alarm_set[0] and current_minute == alarm_set[1] and current_ampm == alarm_set[2]):
            msg = "Alarm! Time to wake up!"
            if window is not None:
                try:
                    window.alert(msg)
                except Exception:
                    print(msg)
            else:
                print(msg)
            print("Alarm triggered!")  # Debug log
            alarm_set = None  # Reset after trigger

async def main():
    setup()
    canvas = document.getElementById("clock-canvas")
    context = canvas.getContext("2d")
    while True:
        update_time_display()
        check_alarm()
        # Render clock using Pygame (transfer to canvas via workaround)
        update_clock()
        # Note: Pyodide can't directly render Pygame to HTML canvas; this is a placeholder
        await asyncio.sleep(1.0 / FPS)
def run_pygame_loop():
    setup()
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
        update_clock()
        check_alarm()
        clock.tick(FPS)
    pygame.quit()


if platform.system() == "Emscripten":
    # Running in browser via Pyodide
    asyncio.ensure_future(main())
    # wire DOM button if available
    if document is not None:
        try:
            btn = document.getElementById("set-alarm")
            if btn is not None:
                btn.onclick = lambda ev=None: set_alarm()
        except Exception:
            pass
else:
    # Running as a local pygame app
    if __name__ == "__main__":
        run_pygame_loop()