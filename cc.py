import os
import sys

import wx
import datetime
from sound_lib import stream
from sound_lib import output as o
import accessible_output2.outputs.auto
import accessible_output2.outputs.sapi5
out = o.Output()
snd = stream.FileStream(file="sounds/time_up.wav")
def play_final_sound():
    try:
        snd.play()
    except Exception as e:
        print("Sound play error:", e)


class CubeCountdown(wx.Frame):
    def __init__(self):
        wx.Frame.__init__(self, None, title="Cube Countdown", size=(400, 480))
        self.panel = wx.Panel(self)

        # --- Settings and Speech Configuration ---
        self.config = wx.Config("CubeCountdown")
        self.speech_output = None # Will be initialized by setup_speech_output

        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.update_timer, self.timer)

        self.remaining_time = 0
        self.target_time = None
        self.event_flags = set()
        self.dark_mode = False

        self.setup_menu()
        self.setup_ui()
        self.setup_speech_output()

        # --- Theme and Appearance Handling ---
        self.apply_system_theme()
        self.Bind(wx.EVT_SYS_COLOUR_CHANGED, self.on_sys_colour_changed)

        # --- Keyboard shortcuts ---
        self.accel_start_id = wx.NewIdRef()
        self.accel_stop_id = wx.NewIdRef()
        self.Bind(wx.EVT_MENU, self.on_start, id=self.accel_start_id)
        self.Bind(wx.EVT_MENU, self.on_stop_hotkey, id=self.accel_stop_id)
        accel_tbl = wx.AcceleratorTable([
            (wx.ACCEL_NORMAL, wx.WXK_RETURN, self.accel_start_id),
            (wx.ACCEL_NORMAL, wx.WXK_NUMPAD_ENTER, self.accel_start_id),
            (wx.ACCEL_NORMAL, wx.WXK_ESCAPE, self.accel_stop_id),
        ])
        self.SetAcceleratorTable(accel_tbl)

        self.Centre()
        self.Show()
        self.update_button_visibility()

    def say(self, text):
        """
        Speaks text using the correct method for the current output engine.
        Handles the difference between .speak() (SAPI5) and .output() (screen readers).
        """
        if not self.speech_output:
            return
        try:
            if hasattr(self.speech_output, 'speak'):
                self.speech_output.speak(text)
            elif hasattr(self.speech_output, 'output'):
                self.speech_output.output(text)
        except Exception as e:
            print(f"Speech error: {e}")

    def setup_menu(self):
        """Creates the main menu bar."""
        menu_bar = wx.MenuBar()
        settings_menu = wx.Menu()

        # Speech Output Submenu
        speech_menu = wx.Menu()
        self.menu_screen_reader = speech_menu.AppendRadioItem(wx.ID_ANY, "Screen Reader")
        self.menu_sapi5 = speech_menu.AppendRadioItem(wx.ID_ANY, "SAPI5")
        settings_menu.AppendSubMenu(speech_menu, "Speech Output")

        menu_bar.Append(settings_menu, "&Settings")
        self.SetMenuBar(menu_bar)

        self.Bind(wx.EVT_MENU, self.on_speech_engine_change, self.menu_screen_reader)
        self.Bind(wx.EVT_MENU, self.on_speech_engine_change, self.menu_sapi5)

    def setup_ui(self):
        """Creates the user interface controls."""
        self.vbox = wx.BoxSizer(wx.VERTICAL)
        panel = self.panel

        # --- Use a FlexGridSizer for the label-control pairs ---
        time_grid = wx.FlexGridSizer(rows=3, cols=2, vgap=5, hgap=5)

        # Create the labels and controls
        hours_label = wx.StaticText(panel, label="Hours:")
        self.hours_ctrl = wx.SpinCtrl(panel, min=0, max=999)

        minutes_label = wx.StaticText(panel, label="Minutes:")
        self.minutes_ctrl = wx.SpinCtrl(panel, min=0, max=59)

        seconds_label = wx.StaticText(panel, label="Seconds:")
        self.seconds_ctrl = wx.SpinCtrl(panel, min=0, max=59)

        # Add items to the grid sizer row by row
        time_grid.Add(hours_label, 0, wx.ALIGN_CENTER_VERTICAL)
        time_grid.Add(self.hours_ctrl, 1, wx.EXPAND)
        time_grid.Add(minutes_label, 0, wx.ALIGN_CENTER_VERTICAL)
        time_grid.Add(self.minutes_ctrl, 1, wx.EXPAND)
        time_grid.Add(seconds_label, 0, wx.ALIGN_CENTER_VERTICAL)
        time_grid.Add(self.seconds_ctrl, 1, wx.EXPAND)

        # Make the second column (the controls) growable
        time_grid.AddGrowableCol(1, 1)

        self.vbox.Add(time_grid, 0, wx.EXPAND | wx.ALL, 5)

        # Target time input
        self.vbox.Add(wx.StaticText(panel, label="Or enter a time to count down to (HH:MM:SS, 24-hour):"), 0, wx.ALL, 5)
        self.target_time_ctrl = wx.TextCtrl(panel)
        self.vbox.Add(self.target_time_ctrl, 0, wx.EXPAND | wx.ALL, 5)

        # Countdown display
        self.display = wx.StaticText(panel, label="Time Remaining: 00:00:00", style=wx.ALIGN_CENTER)
        font = self.display.GetFont()
        font.PointSize += 6
        font = font.Bold()
        self.display.SetFont(font)
        self.vbox.Add(self.display, 0, wx.ALIGN_CENTER | wx.ALL, 10)

        # Buttons
        btn_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.start_btn = wx.Button(panel, label="Start")
        self.stop_btn = wx.Button(panel, label="Stop")
        self.reset_btn = wx.Button(panel, label="Reset")

        self.start_btn.Bind(wx.EVT_BUTTON, self.on_start)
        self.stop_btn.Bind(wx.EVT_BUTTON, self.on_stop)
        self.reset_btn.Bind(wx.EVT_BUTTON, self.on_reset)

        btn_sizer.Add(self.start_btn, 1, wx.ALL, 5)
        btn_sizer.Add(self.stop_btn, 1, wx.ALL, 5)
        btn_sizer.Add(self.reset_btn, 1, wx.ALL, 5)
        self.vbox.Add(btn_sizer, 0, wx.EXPAND)

        panel.SetSizer(self.vbox)

    def setup_speech_output(self):
        """Initializes the speech engine based on saved configuration."""
        engine = self.config.Read("/Speech/Engine", "auto")
        if engine == "sapi5":
            self.speech_output = accessible_output2.outputs.sapi5.SAPI5()
            self.menu_sapi5.Check(True)
        else: # Default to auto/screen reader
            self.speech_output = accessible_output2.outputs.auto.Auto()
            self.menu_screen_reader.Check(True)

    def on_speech_engine_change(self, event):
        """Handles changing the speech output engine via the menu."""
        event_id = event.GetId()
        if event_id == self.menu_sapi5.GetId():
            self.speech_output = accessible_output2.outputs.sapi5.SAPI5()
            self.config.Write("/Speech/Engine", "sapi5")
            self.say("Speech set to SAPI5.")
        else: # Screen Reader
            self.speech_output = accessible_output2.outputs.auto.Auto()
            self.config.Write("/Speech/Engine", "auto")
            self.say("Speech set to Screen Reader.")
        self.config.Flush()

    def on_sys_colour_changed(self, event):
        self.apply_system_theme()
        event.Skip()

    def apply_system_theme(self):
        is_dark = wx.SystemSettings.GetAppearance().IsDark()
        self.dark_mode = is_dark
        if is_dark:
            bg_col = wx.Colour(30, 30, 30)
            fg_col = wx.Colour(220, 220, 220)
        else:
            bg_col = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW)
            fg_col = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT)
        self.SetBackgroundColour(bg_col)
        self.panel.SetBackgroundColour(bg_col)
        self.panel.SetForegroundColour(fg_col)
        for child in self.panel.GetChildren():
            child.SetBackgroundColour(bg_col)
            child.SetForegroundColour(fg_col)
        self.panel.Refresh()
        self.Refresh()

    def update_button_visibility(self):
        is_running = self.timer.IsRunning()
        self.start_btn.Show(not is_running)
        self.stop_btn.Show(is_running)
        self.reset_btn.Show(is_running or self.remaining_time > 0)
        self.Layout()

    def on_start(self, event):
        self.event_flags.clear()
        now = datetime.datetime.now()

        # Case 1: Target Time Input
        if self.target_time_ctrl.GetValue():
            try:
                target_str = self.target_time_ctrl.GetValue().strip()
                h, m, s = map(int, target_str.split(":"))
                self.target_time = now.replace(hour=h, minute=m, second=s, microsecond=0)
                if self.target_time < now:
                    self.target_time += datetime.timedelta(days=1)
            except Exception:
                wx.MessageBox("Invalid target time format. Use HH:MM:SS (24-hour).", "Error", wx.OK | wx.ICON_ERROR)
                return
        # Case 2: Duration Input
        else:
            duration_seconds = (
                self.hours_ctrl.GetValue() * 3600 +
                self.minutes_ctrl.GetValue() * 60 +
                self.seconds_ctrl.GetValue()
            )
            
            if duration_seconds <= 0:
                wx.MessageBox("Please enter a time greater than 0.", "Error", wx.OK | wx.ICON_ERROR)
                return
            
            # Set the target time based on the duration
            self.target_time = now + datetime.timedelta(seconds=duration_seconds)

        # Calculate initial remaining time (plus 1 second to round up effectively for display)
        self.calculate_remaining_time()

        self.update_display()
        
        # Start timer with 100ms precision to catch seconds changing faster
        self.timer.Start(100) 
        self.say("Countdown started")
        self.update_button_visibility()

    def on_stop(self, event):
        self.timer.Stop()
        self.say("Countdown stopped.")
        self.update_button_visibility()

    def on_stop_hotkey(self, event):
        if self.timer.IsRunning():
            self.on_stop(event)

    def on_reset(self, event):
        self.timer.Stop()
        self.remaining_time = 0
        self.display.SetLabel("Time Remaining: 00:00:00")
        self.say("Countdown reset.")
        self.event_flags.clear()
        self.update_button_visibility()

    def calculate_remaining_time(self):
        """Calculates seconds remaining based on target vs now."""
        now = datetime.datetime.now()
        delta = self.target_time - now
        # converting to int floors the value. 
        # If 0.9s remains, total_seconds() is 0.9. int() is 0. 
        # We want to round UP for the countdown display usually.
        # However, for logic consistency with 'seconds', standard rounding is okay
        # as long as we update frequently.
        import math
        self.remaining_time = int(math.ceil(delta.total_seconds()))

    def update_timer(self, event):
        # Do not decrement (-= 1). Recalculate from wall clock!
        self.calculate_remaining_time()
        
        self.update_display()
        self.check_events()

        if self.remaining_time <= 0:
            self.timer.Stop()
            play_final_sound()
            self.say("Time's up!")
            self.display.SetLabel("Time Remaining: 00:00:00")
            self.update_button_visibility()

    def update_display(self):
        # Ensure we don't display negative numbers
        display_time = max(0, self.remaining_time)
        hours, remainder = divmod(display_time, 3600)
        minutes, seconds = divmod(remainder, 60)
        self.display.SetLabel(f"Time Remaining: {hours:02}:{minutes:02}:{seconds:02}")

    def check_events(self):
        # We need to be careful not to trigger events multiple times because
        # the timer now runs faster (100ms). The Set checks handle this.
        
        if self.remaining_time <= 0:
            return

        if self.remaining_time % 3600 == 0 and self.remaining_time >= 3600:
            hours = self.remaining_time // 3600
            if f"{hours}_hours" not in self.event_flags:
                hrnoun = "hour" if hours == 1 else "hours"
                self.say(f"{hours} {hrnoun} remaining.")
                self.event_flags.add(f"{hours}_hours")
        elif self.remaining_time % 60 == 0 and 60 <= self.remaining_time < 3600:
            minutes = self.remaining_time // 60
            if minutes in (30, 15, 10, 5, 4, 3, 2, 1) and f"{minutes}_minutes" not in self.event_flags:
                minnoun = "minute" if minutes == 1 else "minutes"
                self.say(f"{minutes} {minnoun} remaining.")
                self.event_flags.add(f"{minutes}_minutes")
        elif self.remaining_time < 60:
            if self.remaining_time == 30 and "30_seconds" not in self.event_flags:
                self.say("30 seconds remaining.")
                self.event_flags.add("30_seconds")
            elif self.remaining_time == 15 and "15_seconds" not in self.event_flags:
                self.say("15 seconds remaining.")
                self.event_flags.add("15_seconds")
            elif 0 < self.remaining_time <= 10 and self.remaining_time not in self.event_flags:
                self.say(str(self.remaining_time))
                self.event_flags.add(self.remaining_time)


def main():
    app = wx.App(False)
    frame = CubeCountdown()
    app.MainLoop()


if __name__ == "__main__":
    main()