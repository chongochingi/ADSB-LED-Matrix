import board
import displayio
import framebufferio
import rgbmatrix
import terminalio
import wifi
import socketpool
import adafruit_requests
import time
import math
import gc
import json
from adafruit_display_text import label
from secrets import secrets

displayio.release_displays()

pins = (board.GP2, board.GP3, board.GP4, board.GP5, board.GP8, board.GP9, 
        board.GP10, board.GP16, board.GP18, board.GP20, board.GP11, board.GP12, board.GP13)

matrix = rgbmatrix.RGBMatrix(width=64, height=32, bit_depth=4, rgb_pins=pins[:6], 
                             addr_pins=pins[6:10], clock_pin=pins[10], latch_pin=pins[11], output_enable_pin=pins[12])
display = framebufferio.FramebufferDisplay(matrix, auto_refresh=True)

group = displayio.Group()
call_lbl = label.Label(terminalio.FONT, color=0x00FF00, x=0, y=4)
alt_lbl  = label.Label(terminalio.FONT, color=0x0000FF, x=0, y=12)
dist_lbl = label.Label(terminalio.FONT, color=0xFF0000, x=0, y=20)
route_lbl = label.Label(terminalio.FONT, color=0xFFFF00, x=0, y=28)

group.append(call_lbl)
group.append(alt_lbl)
group.append(dist_lbl)
group.append(route_lbl)
display.root_group = group

HOME_LAT = 
HOME_LON = 
URL = ""

def get_dist(lat, lon):
    R = 3440.065
    dlat, dlon = math.radians(lat - HOME_LAT), math.radians(lon - HOME_LON)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(HOME_LAT)) * math.cos(math.radians(lat)) * math.sin(dlon/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

pool = socketpool.SocketPool(wifi.radio)
requests = adafruit_requests.Session(pool, None)

while True:
    try:
        gc.collect()
        if not wifi.radio.connected:
            wifi.radio.connect(secrets['ssid'], secrets['password'])
        
        response = requests.get(URL + "?t=" + str(time.time()), timeout=5)
        
        targets = []
        buffer = b""
        
        for chunk in response.iter_content(chunk_size=1024):
            if not chunk:
                break
            buffer += chunk
            
            while True:
                start = buffer.find(b'{"hex":')
                if start == -1:
                    if len(buffer) > 20:
                        buffer = buffer[-20:]
                    break
                
                braces = 0
                end = -1
                for i in range(start, len(buffer)):
                    if buffer[i] == 123:
                        braces += 1
                    elif buffer[i] == 125:
                        braces -= 1
                        if braces == 0:
                            end = i
                            break
                
                if end == -1:
                    break
                    
                ac_str = buffer[start:end+1]
                try:
                    ac = json.loads(ac_str.decode('ascii', 'ignore'))
                    if ac.get('lat') and ac.get('lon'):
                        d = get_dist(ac['lat'], ac['lon'])
                        targets.append({
                            'c': ac.get('flight', 'UNK').strip(), 
                            'a': ac.get('alt_baro', 0), 
                            'd': d,
                            't': ac.get('t', ''),
                            'gs': ac.get('gs', 0),
                            'hex': ac.get('hex', 'UNK')
                        })
                except Exception:
                    pass
                
                buffer = buffer[end+1:]
                
        response.close()
        gc.collect()
        
        targets = sorted(targets, key=lambda x: x['d'])[:10]
        
        if targets:
            for t in targets:
                call_lbl.text = t['c']
                alt_lbl.text = str(t['a']) + "ft"
                dist_lbl.text = str(round(t['d'], 1)) + "nm"
                
                if t['t']:
                    route_lbl.text = "TYP " + str(t['t'])[:6]
                elif t['gs']:
                    route_lbl.text = "SPD " + str(t['gs']) + "kt"
                else:
                    route_lbl.text = "HEX " + str(t['hex'])[:6].upper()
                    
                time.sleep(3)
        else:
            call_lbl.text = "NO"
            alt_lbl.text = "TRAFFIC"
            dist_lbl.text = ""
            route_lbl.text = ""
            time.sleep(5)
            
    except Exception as e:
        print(e)
        call_lbl.text = "NET"
        alt_lbl.text = "ERR"
        dist_lbl.text = ""
        route_lbl.text = ""
        gc.collect()
        time.sleep(5)