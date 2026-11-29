"""Named seconds shared by choreography, attachment and audio."""
from math import isfinite


class Cues:
    def __init__(self, **times):
        if any(not isfinite(v) or v<0 for v in times.values()):
            raise ValueError('Cue times must be finite, nonnegative seconds')
        self._times=dict(times)

    def __getitem__(self,name):
        return self._times[name]

    def at(self,name,offset=0):
        return self[name]+offset
