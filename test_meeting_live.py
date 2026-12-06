"""Hardware-free tests: validate the DSP, routing and stream lifecycle."""
import queue
import threading
import unittest
import numpy as np
from meeting_live import choose_cable, physical_mics, make_board, stream_worker, physical_outputs, headphone_default

from meeting_cli import validate_config

class FakeStream:
    input_device_names=["Mic", "CABLE Output (VB-Audio Virtual Cable)"]
    output_device_names=["Speakers", "CABLE Input (VB-Audio Virtual Cable)"]
    def __init__(self, **kwargs):
        self.kwargs=kwargs
        self.running=False
        self.sample_rate=48000
    def __enter__(self):
        self.running=True
        return self
    def __exit__(self, *args):
        self.running=False

class Tests(unittest.TestCase):
    def test_auto_config(self):
        cfg={"mic":"Mic","monitor":None,"pitch":-1.5}
        ins=FakeStream.input_device_names; outs=FakeStream.output_device_names
        self.assertEqual(validate_config(cfg,ins,outs),("Mic",outs[1],None,-1.5))
        for broken in (dict(cfg,mic="Missing"),dict(cfg,monitor="Missing"),dict(cfg,pitch=99)):
            with self.assertRaises((RuntimeError,ValueError)):
                validate_config(broken,ins,outs)
        with self.assertRaises(RuntimeError):
            validate_config(cfg,ins,["Speakers"])
    def test_route(self):
        self.assertEqual(physical_mics(FakeStream.input_device_names),["Mic"])
        self.assertEqual(choose_cable(FakeStream.input_device_names,FakeStream.output_device_names),
                         FakeStream.output_device_names[1])
        with self.assertRaises(RuntimeError):
            choose_cable(["Mic"],["Speakers"])
    def test_dsp(self):
        signal=(0.1*np.sin(2*np.pi*440*np.arange(48000)/48000)).astype(np.float32)
        for pitch in (-4,0,4):
            processed=make_board(pitch)(signal,48000)
            self.assertTrue(processed.size > 0)
            self.assertTrue(np.isfinite(processed).all())
            self.assertGreater(float(np.max(np.abs(processed))),0.001)
    def test_lifecycle(self):
        events=queue.Queue(); stop=threading.Event()
        t=threading.Thread(target=stream_worker,args=("Mic",FakeStream.output_device_names[1],
                                                       -2,512,stop,events,FakeStream),daemon=True)
        t.start()
        try:
            self.assertEqual(events.get(timeout=5)[0],"ready")
        finally:
            stop.set(); t.join(5)
        self.assertFalse(t.is_alive())
        self.assertEqual(events.get(timeout=5)[0],"stopped")
    def test_monitor_and_preview(self):
        self.assertEqual(physical_outputs(["Headphones","CABLE Input"]),["Headphones"])
        self.assertEqual(headphone_default(["Speakers","Headphones"]),"Headphones")
        for preview in (False,True):
            events=queue.Queue(); stop=threading.Event()
            target="Speakers" if preview else FakeStream.output_device_names[1]
            t=threading.Thread(target=stream_worker,args=("Mic",target,-1.5,512,stop,events,FakeStream),
                               kwargs={"monitor":"Speakers","preview":preview},daemon=True)
            t.start()
            try:self.assertEqual(events.get(timeout=5)[0],"ready")
            finally:stop.set(); t.join(5)
            self.assertFalse(t.is_alive())
            self.assertEqual(events.get(timeout=5)[0],"stopped")
    def test_reject_loop(self):
        events=queue.Queue()
        stream_worker(FakeStream.input_device_names[1],FakeStream.output_device_names[1],
                      -2,512,threading.Event(),events,FakeStream)
        self.assertEqual(events.get()[0],"error")
        self.assertEqual(events.get()[0],"stopped")

if __name__ == "__main__":
    unittest.main()
