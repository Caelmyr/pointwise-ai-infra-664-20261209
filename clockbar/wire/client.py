"""Binary stream client for a cooperating calibration workbench."""
import json
from .contracts import MAX_INPUT, WireError

MAX_REPLY = 1024 * 1024


class ClockClient:
    def __init__(self,requests,responses):
        self.requests = requests
        self.responses = responses

    def exchange(self,command):
        request = json.dumps(command,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')+b'\n'
        if len(request)>MAX_INPUT:
            raise WireError('outgoing frame exceeds 8 MiB')
        self.requests.write(request)
        self.requests.flush()
        response = self.responses.readline(MAX_REPLY+1)
        if not response:
            raise EOFError('no reply to clock request')
        if len(response)>MAX_REPLY:
            raise WireError('clock reply exceeds 1 MiB')
        try:
            obj = json.loads(response.decode('utf-8'))
        except (ValueError,RecursionError) as failure:
            raise WireError('clock reply must be valid JSON') from failure
        if not isinstance(obj,dict):
            raise WireError('clock reply must be an object')
        if 'error' in obj:
            raise WireError(obj['error'])
        return obj

    def calibrate(self,name,codes,anchors,probe=None):
        command = {'op':'calibrate','id':name,'codes':codes,'anchors':anchors}
        if probe is not None:
            command['probe']=probe
        reply = self.exchange(command)
        if reply.get('calibrated') != name:
            raise WireError('calibration reply id differs')
        return reply

    def read(self,name):
        reply = self.exchange({'op':'read','id':name})
        if reply.get('id') != name or 'certified' not in reply:
            raise WireError('certificate reply does not identify this calibration')
        return reply

    def project(self,name,tick):
        reply = self.exchange({'op':'project','id':name,'tick':tick})
        if reply.get('id') != name or reply.get('tick') != tick or 'time' not in reply:
            raise WireError('projection reply does not identify this sample')
        return reply['time']
