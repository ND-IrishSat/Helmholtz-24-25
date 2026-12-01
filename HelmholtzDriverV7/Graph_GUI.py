from collections import deque
from tkinter import *

import matplotlib.pyplot as plt
import numpy as np
from cage_hardware import CageHardware
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


class GraphGui:
    def __init__(self, root: Tk, cage: CageHardware):
        """
        Graph GUI - RIGHT SIDE of the window.
        Polls CageHardware on the Tkinter main thread via root.after().
        """
        self.root = root
        self.cage = cage
        self.live_mode = True
        self._after_id = None

        # Container frame for all graphs - RIGHT SIDE (row=0, column=1)
        self.container_frame = Frame(root, bg="white")
        self.container_frame.grid(row=0, column=1, rowspan=3, padx=10, pady=10, sticky="nsew")

        # Frame and figure tracking
        self.frames = []
        self.figs = []
        self.totalframes = 0

        # Sliding window buffers (bounded to avoid unbounded memory growth)
        self.window_size = 500
        self.sample_count = 0
        self.time_buf = deque(maxlen=self.window_size)
        self.xmag = deque(maxlen=self.window_size)
        self.ymag = deque(maxlen=self.window_size)
        self.zmag = deque(maxlen=self.window_size)
        self.sim = deque(maxlen=self.window_size)
        self.tot = deque(maxlen=self.window_size)

        # Add the first chart automatically
        self.AddMasterFrame()
        self.AddGraph()

        # Start main-thread UI polling loop (100 ms interval)
        self._poll_loop()

    def _poll_loop(self) -> None:
        """Main-thread UI timer loop (replaces unsafe daemon thread)."""
        if self.live_mode:
            self.update_plot()
        self._after_id = self.root.after(100, self._poll_loop)

    def stop_polling(self) -> None:
        """Cancel scheduled Tkinter callbacks on window close."""
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None

    def AddMasterFrame(self) -> None:
        """Create a new frame for a chart."""
        frame = LabelFrame(
            self.container_frame,
            text=f"Display Manager-{len(self.frames) + 1}",
            pady=5,
            padx=5,
            bg="white",
        )
        self.frames.append(frame)
        self.totalframes = len(self.frames) - 1

        frame.grid(row=self.totalframes, column=0, padx=5, pady=5, sticky="nsew")
        self.container_frame.grid_rowconfigure(self.totalframes, weight=1)
        self.container_frame.grid_columnconfigure(0, weight=1)

    def AddGraph(self) -> None:
        """Setup the figure, axes, reusable Line2D artists, and canvas."""
        fig = plt.Figure(figsize=(8, 4), dpi=80)
        ax = fig.add_subplot(111)
        canvas = FigureCanvasTkAgg(fig, master=self.frames[self.totalframes])

        ax.set_ylabel("Magnetic Field (uT)")
        ax.set_xlabel("Time (S)")
        ax.set_ylim(-5, 45)

        # Initialize Line2D objects once for fast in-place updates
        (self.tot_line,) = ax.plot([], [], color="black", label="Total Field")
        (self.sim_line,) = ax.plot([], [], color="red", label="Simulated Field")
        ax.legend(loc="upper left")

        self.figs.append((fig, ax, canvas))

        canvas.get_tk_widget().grid(column=1, row=0, sticky="nsew")
        self.frames[self.totalframes].grid_columnconfigure(1, weight=1)
        self.frames[self.totalframes].grid_rowconfigure(0, weight=1)

    def update_plot(self) -> None:
        """Fetch latest immutable (x, y, z) snapshot from CageHardware and redraw."""
        mag = self.cage.get_magnetometer()

        if mag is not None and len(mag) >= 3:
            bx, by, bz = float(mag[0]), float(mag[1]), float(mag[2])
        elif self.xmag:
            # Hold last valid reading if sensor hasn't produced a new sample yet
            bx, by, bz = self.xmag[-1], self.ymag[-1], self.zmag[-1]
        else:
            # Wait until first valid packet arrives before plotting
            return

        # Optional: if you add get_latest_sim() to CageHardware, fetch it here
        sim_val = getattr(self.cage, "get_latest_sim", lambda: 0.0)()

        current_mag = float(np.sqrt(bx**2 + by**2 + bz**2))

        # Spike filter (> 30 uT single-step jump rejection)
        if len(self.tot) > 10:
            prev_mag = self.tot[-1]
            if abs(current_mag - prev_mag) > 30:
                print(f"Jump filtered: {current_mag:.2f} vs {prev_mag:.2f}")
                current_mag = prev_mag

        self.xmag.append(bx)
        self.ymag.append(by)
        self.zmag.append(bz)
        self.sim.append(sim_val)
        self.tot.append(current_mag)
        self.time_buf.append(self.sample_count * 0.1)
        self.sample_count += 1

        # Update existing Line2D data instead of clearing the axes every 100 ms
        _, ax, canvas = self.figs[self.totalframes]
        t_data = list(self.time_buf)
        self.tot_line.set_data(t_data, list(self.tot))
        self.sim_line.set_data(t_data, list(self.sim))

        ax.set_xlim(t_data[0], max(t_data[-1], t_data[0] + 1.0))
        canvas.draw_idle()

    def set_graph(self, totalMag, simMag, timeVector) -> None:
        """Display static post-simulation results (pauses live scrolling until resumed)."""
        self.live_mode = False
        _, ax, canvas = self.figs[self.totalframes]
        ax.set_xlabel("Time (mS)")
        self.tot_line.set_data(timeVector, totalMag)
        self.sim_line.set_data(timeVector, simMag)
        ax.relim()
        ax.autoscale_view()
        canvas.draw_idle()

    def resume_live(self) -> None:
        """Switch back to live CageHardware telemetry plotting."""
        _, ax, _ = self.figs[self.totalframes]
        ax.set_xlabel("Time (S)")
        ax.set_ylim(-5, 45)
        self.live_mode = True