import time
import gi
gi.require_version('Gst', '1.0')
from gi.repository import Gst
import hailo
from hailo_apps_infra.hailo_rpi_common import app_callback_class
from hailo_apps_infra.detection_pipeline_simple_custom import GStreamerDetectionCustomApp

import socket
import struct
import sys

class MsgSender:
    multicast_group = '224.1.1.1'
    multicast_port = 8888
    local_address = '192.168.0.109'

    def start(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        ttl = struct.pack('b', 2)
        self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, ttl)

        self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(self.local_address))

    def send(self, msg):
        sent = self.sock.sendto(msg.encode(), (self.multicast_group, self.multicast_port))
        print(f'Sent {sent} bytes to {self.multicast_group}:{self.multicast_port}')

    def end(self):
        self.sock.close()

# User-defined class to be used in the callback function: Inheritance from the app_callback_class
class user_app_callback_class(app_callback_class):
    def __init__(self):
        self.send_interval = 1
        self.last_send = time.time()
        self.detections = set()
        self.sender = MsgSender()
        self.sender.start()

        super().__init__()

    def detected(self, detections):
        now = time.time()
        labels = set([d.get_label() for d in detections])
        self.detections |= labels
        if (now - self.last_send) >= self.send_interval:
            self.sender.send("\n".join(list(self.detections)))
            self.last_send = now
            self.detections = set()


# User-defined callback function: This is the callback function that will be called when data is available from the pipeline
def app_callback(pad, info, user_data):
    now = time.time()
    buffer = info.get_buffer()  # Get the GstBuffer from the probe info
    if buffer is None:  # Check if the buffer is valid
        return Gst.PadProbeReturn.OK
    detections = hailo.get_roi_from_buffer(buffer).get_objects_typed(hailo.HAILO_DETECTION)  # Get the detections from the buffer & Parse the detections
    user_data.detected(detections)
    return Gst.PadProbeReturn.OK

if __name__ == "__main__":
    user_data = user_app_callback_class()  # Create an instance of the user app callback class
    app = GStreamerDetectionCustomApp(app_callback, user_data)
    app.run()
