"""
CDR Analyzer - Phone Call Detail Records
=========================================
Built for real CDR data with columns:
sr_no, date, time, datetime, number_used,
usage_sec, usage_min, billed_usage, free_usage,
chargeable_usage, amount

Libraries: tkinter, pandas, matplotlib
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pandas as pd
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import os
import threading
import json
try:
    import urllib.request as urlreq
    REQUESTS_OK = True
except Exception:
    REQUESTS_OK = False

# ─────────────────────────────────────────────────────────────────────────────
# Theme Colors
# ─────────────────────────────────────────────────────────────────────────────
C = {
    "bg":      "#0f1923",
    "surface": "#162030",
    "card":    "#1e2d40",
    "card2":   "#243448",
    "accent":  "#2196f3",
    "accent2": "#00bcd4",
    "text":    "#e8f0fe",
    "muted":   "#7a9cbf",
    "success": "#26c98a",
    "warning": "#f5a623",
    "danger":  "#ef5350",
    "border":  "#2e4060",
}

CHART_PALETTE = ["#2196f3","#26c98a","#f5a623","#ef5350",
                 "#9c27b0","#00bcd4","#ff7043","#8bc34a","#607d8b"]

def short_num(n):
    s = str(n)
    return "..."+s[-5:] if len(s) > 5 else s


# ─────────────────────────────────────────────────────────────────────────────
# App
# ─────────────────────────────────────────────────────────────────────────────
class CDRApp:
    def __init__(self, root):
        self.root = root
        self.root.title("  CDR Analyzer - Call Detail Records")
        self.root.geometry("1280x780")
        self.root.configure(bg=C["bg"])
        self.root.minsize(960, 620)

        self.df = None
        self.filtered_df = None
        self.current_fig = None
        self.canvas_widget = None

        self._build_ui()

    def _build_ui(self):
        self._build_topbar()
        self._build_statbar()
        self._build_notebook()

    # ── Top Bar ───────────────────────────────────────────────────────────────
    def _build_topbar(self):
        bar = tk.Frame(self.root, bg=C["surface"], pady=10, padx=16)
        bar.pack(fill="x")

        tk.Label(bar, text="CDR Analyzer",
                 font=("Segoe UI", 17, "bold"),
                 bg=C["surface"], fg=C["accent"]).pack(side="left")

        def btn(parent, text, cmd, color):
            return tk.Button(parent, text=text, command=cmd,
                             bg=color, fg="white", relief="flat",
                             font=("Segoe UI", 10), cursor="hand2",
                             padx=14, pady=6,
                             activebackground=color)

        btn(bar, "Load CDR File",    self._load_file,   C["accent"]).pack(side="left", padx=(24,6))
        btn(bar, "Load Sample Data", self._load_sample, C["accent2"]).pack(side="left", padx=6)
        btn(bar, "Clear",            self._clear,       C["card"]).pack(side="left", padx=6)

        self.lbl_file = tk.Label(bar, text="No file loaded",
                                 font=("Segoe UI", 9), bg=C["surface"], fg=C["muted"])
        self.lbl_file.pack(side="left", padx=16)

    # ── Stat Bar ──────────────────────────────────────────────────────────────
    def _build_statbar(self):
        frame = tk.Frame(self.root, bg=C["bg"], padx=12, pady=8)
        frame.pack(fill="x")
        self.stat_vars = {}
        cards = [
            ("calls",     "Total Calls",       "0",       C["accent"]),
            ("numbers",   "Unique Numbers",    "0",       C["accent2"]),
            ("total_min", "Total Talk Time",   "0 min",   C["warning"]),
            ("avg_sec",   "Avg Duration",      "0 sec",   C["success"]),
            ("max_call",  "Longest Call",      "0 sec",   C["danger"]),
            ("days",      "Active Days",       "0",       C["muted"]),
        ]
        for key, label, default, color in cards:
            card = tk.Frame(frame, bg=C["card"], padx=16, pady=10,
                            highlightthickness=1, highlightbackground=C["border"])
            card.pack(side="left", padx=6, pady=2)
            tk.Label(card, text=label, font=("Segoe UI", 9),
                     bg=C["card"], fg=C["muted"]).pack()
            var = tk.StringVar(value=default)
            tk.Label(card, textvariable=var, font=("Segoe UI", 15, "bold"),
                     bg=C["card"], fg=color).pack()
            self.stat_vars[key] = var

    # ── Notebook ──────────────────────────────────────────────────────────────
    def _build_notebook(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook", background=C["bg"], borderwidth=0)
        style.configure("TNotebook.Tab",
                        background=C["card2"], foreground=C["muted"],
                        padding=[16,6], font=("Segoe UI", 10))
        style.map("TNotebook.Tab",
                  background=[("selected", C["accent"])],
                  foreground=[("selected","white")])

        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=12, pady=(0,12))
        self.nb = nb

        self.tab_table    = tk.Frame(nb, bg=C["bg"])
        self.tab_graphs   = tk.Frame(nb, bg=C["bg"])
        self.tab_summary  = tk.Frame(nb, bg=C["bg"])
        self.tab_location = tk.Frame(nb, bg=C["bg"])

        nb.add(self.tab_table,    text="  CDR Table  ")
        nb.add(self.tab_graphs,   text="  Graphs  ")
        nb.add(self.tab_summary,  text="  Summary Report  ")
        nb.add(self.tab_location, text="  Cell Location Lookup  ")

        self._build_table_tab()
        self._build_graphs_tab()
        self._build_summary_tab()
        self._build_location_tab()

    # ── Table Tab ─────────────────────────────────────────────────────────────
    def _build_table_tab(self):
        fbar = tk.Frame(self.tab_table, bg=C["bg"], padx=10, pady=8)
        fbar.pack(fill="x")

        tk.Label(fbar, text="Search Number:",
                 bg=C["bg"], fg=C["muted"], font=("Segoe UI", 10)).pack(side="left")

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self._apply_filter())
        tk.Entry(fbar, textvariable=self.search_var,
                 bg=C["card"], fg=C["text"], insertbackground=C["text"],
                 relief="flat", font=("Segoe UI", 10), width=20).pack(side="left", padx=8)

        tk.Label(fbar, text="Filter Duration:",
                 bg=C["bg"], fg=C["muted"], font=("Segoe UI", 10)).pack(side="left", padx=(16,4))
        self.dur_var = tk.StringVar(value="All")
        for opt in ["All", "< 1 min", "1-5 min", "> 5 min"]:
            tk.Radiobutton(fbar, text=opt, variable=self.dur_var, value=opt,
                           command=self._apply_filter,
                           bg=C["bg"], fg=C["text"], selectcolor=C["accent"],
                           activebackground=C["bg"],
                           font=("Segoe UI", 10)).pack(side="left", padx=6)

        cols = ("Sr", "Date", "Time", "Number Used", "Duration (sec)",
                "Duration (min)", "Billed", "Free", "Charged", "Amount")
        tw_frame = tk.Frame(self.tab_table, bg=C["bg"])
        tw_frame.pack(fill="both", expand=True, padx=10, pady=(0,8))

        style = ttk.Style()
        style.configure("CDR.Treeview",
                        background=C["card"], foreground=C["text"],
                        fieldbackground=C["card"], rowheight=26,
                        font=("Segoe UI", 9))
        style.configure("CDR.Treeview.Heading",
                        background=C["accent"], foreground="white",
                        font=("Segoe UI", 9, "bold"), relief="flat")
        style.map("CDR.Treeview",
                  background=[("selected", C["accent"])])

        self.tree = ttk.Treeview(tw_frame, columns=cols, show="headings",
                                 style="CDR.Treeview")
        widths = [40, 90, 75, 135, 110, 110, 65, 65, 75, 70]
        for col, w in zip(cols, widths):
            self.tree.heading(col, text=col, command=lambda c=col: self._sort(c))
            self.tree.column(col, width=w, anchor="center", minwidth=40)

        vsb = ttk.Scrollbar(tw_frame, orient="vertical",   command=self.tree.yview)
        hsb = ttk.Scrollbar(tw_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tw_frame.rowconfigure(0, weight=1)
        tw_frame.columnconfigure(0, weight=1)

        self.row_count_lbl = tk.Label(self.tab_table, text="Rows: 0",
                                      bg=C["bg"], fg=C["muted"], font=("Segoe UI", 9))
        self.row_count_lbl.pack(anchor="w", padx=10, pady=(0,4))

    # ── Graphs Tab ────────────────────────────────────────────────────────────
    def _build_graphs_tab(self):
        ctrl = tk.Frame(self.tab_graphs, bg=C["bg"], padx=10, pady=8)
        ctrl.pack(fill="x")

        tk.Label(ctrl, text="Select Graph:",
                 bg=C["bg"], fg=C["muted"], font=("Segoe UI", 10)).pack(side="left")

        self.graph_var = tk.StringVar(value="Dashboard (All Charts)")
        graph_options = [
            "Dashboard (All Charts)",
            "Calls Per Day",
            "Top Contacts by Call Count",
            "Top Contacts by Total Duration",
            "Hourly Call Pattern",
            "Call Duration Distribution",
            "Daily Total Talk Time",
        ]
        combo = ttk.Combobox(ctrl, textvariable=self.graph_var,
                             values=graph_options, state="readonly",
                             font=("Segoe UI", 10), width=28)
        combo.pack(side="left", padx=8)
        combo.bind("<<ComboboxSelected>>", lambda e: self._plot())

        tk.Button(ctrl, text="Show Graph", command=self._plot,
                  bg=C["accent"], fg="white", relief="flat",
                  font=("Segoe UI", 10), cursor="hand2",
                  padx=12, pady=5).pack(side="left", padx=8)

        tk.Button(ctrl, text="Save Image", command=self._save_graph,
                  bg=C["card2"], fg=C["text"], relief="flat",
                  font=("Segoe UI", 10), cursor="hand2",
                  padx=12, pady=5).pack(side="left", padx=4)

        self.chart_frame = tk.Frame(self.tab_graphs, bg=C["bg"])
        self.chart_frame.pack(fill="both", expand=True, padx=10, pady=8)

    # ── Summary Tab ───────────────────────────────────────────────────────────
    def _build_summary_tab(self):
        wrap = tk.Frame(self.tab_summary, bg=C["bg"])
        wrap.pack(fill="both", expand=True, padx=14, pady=12)

        tk.Label(wrap, text="CDR Summary Report",
                 font=("Segoe UI", 14, "bold"),
                 bg=C["bg"], fg=C["accent"]).pack(anchor="w")
        tk.Frame(wrap, bg=C["border"], height=1).pack(fill="x", pady=8)

        self.summary_text = tk.Text(wrap, bg=C["card"], fg=C["text"],
                                    font=("Courier New", 10),
                                    relief="flat", padx=14, pady=12,
                                    wrap="word", insertbackground=C["text"])
        self.summary_text.pack(fill="both", expand=True)
        self._set_summary("Load a CDR file to generate the summary report.")

    # ── Load / Parse ──────────────────────────────────────────────────────────
    def _load_file(self):
        path = filedialog.askopenfilename(
            title="Open CDR File",
            filetypes=[("CSV files","*.csv"), ("Excel files","*.xlsx *.xls"),
                       ("All files","*.*")]
        )
        if path:
            self._parse(path)

    def _load_sample(self):
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cdr_output.csv")
        if os.path.exists(p):
            self._parse(p)
        else:
            messagebox.showwarning("Not Found",
                "cdr_output.csv not found in the same folder as this script.")

    def _parse(self, path):
        try:
            ext = os.path.splitext(path)[1].lower()
            df  = pd.read_excel(path) if ext in (".xlsx",".xls") else pd.read_csv(path)
            df.columns = [c.strip().lower().replace(" ","_") for c in df.columns]

            df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
            df["date_only"] = df["datetime"].dt.date
            df["hour"]      = df["datetime"].dt.hour

            for col in ("usage_sec","usage_min","billed_usage",
                        "free_usage","chargeable_usage","amount"):
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

            self.df = df
            self.filtered_df = df.copy()

            self.lbl_file.config(
                text="Loaded: {} ({} records)".format(os.path.basename(path), len(df)),
                fg=C["success"])

            self._update_stats()
            self._populate_table(df)
            self._update_summary()
            self._plot()

        except Exception as e:
            messagebox.showerror("Load Error", str(e))

    # ── Stats ──────────────────────────────────────────────────────────────────
    def _update_stats(self):
        df = self.filtered_df
        if df is None or len(df) == 0:
            return
        total     = len(df)
        unique    = df["number_used"].nunique() if "number_used" in df.columns else 0
        total_min = df["usage_sec"].sum() / 60  if "usage_sec" in df.columns else 0
        pos_dur   = df[df["usage_sec"] > 0]["usage_sec"] if "usage_sec" in df.columns else pd.Series([])
        avg_sec   = pos_dur.mean() if len(pos_dur) else 0
        max_sec   = df["usage_sec"].max() if "usage_sec" in df.columns else 0
        days      = df["date_only"].nunique() if "date_only" in df.columns else 0

        self.stat_vars["calls"].set(str(total))
        self.stat_vars["numbers"].set(str(unique))
        self.stat_vars["total_min"].set("{:.1f} min".format(total_min))
        self.stat_vars["avg_sec"].set("{:.0f} sec".format(avg_sec))
        self.stat_vars["max_call"].set("{:.0f} sec".format(max_sec))
        self.stat_vars["days"].set(str(days))

    # ── Filter ────────────────────────────────────────────────────────────────
    def _apply_filter(self):
        if self.df is None:
            return
        df     = self.df.copy()
        search = self.search_var.get().strip()
        dur    = self.dur_var.get()

        if search and "number_used" in df.columns:
            df = df[df["number_used"].astype(str).str.contains(search, na=False)]

        if dur == "< 1 min":
            df = df[df["usage_sec"] < 60]
        elif dur == "1-5 min":
            df = df[(df["usage_sec"] >= 60) & (df["usage_sec"] <= 300)]
        elif dur == "> 5 min":
            df = df[df["usage_sec"] > 300]

        self.filtered_df = df
        self._populate_table(df)
        self._update_stats()

    # ── Populate Table ────────────────────────────────────────────────────────
    def _populate_table(self, df):
        for row in self.tree.get_children():
            self.tree.delete(row)

        col_map = {
            "Sr":             "sr_no",
            "Date":           "date",
            "Time":           "time",
            "Number Used":    "number_used",
            "Duration (sec)": "usage_sec",
            "Duration (min)": "usage_min",
            "Billed":         "billed_usage",
            "Free":           "free_usage",
            "Charged":        "chargeable_usage",
            "Amount":         "amount",
        }

        for i, (_, row) in enumerate(df.iterrows()):
            vals = []
            for disp, data in col_map.items():
                v = row.get(data, "")
                vals.append("" if pd.isnull(v) else str(v))
            tag = "even" if i % 2 == 0 else "odd"
            self.tree.insert("", "end", values=vals, tags=(tag,))

        self.tree.tag_configure("even", background=C["card"])
        self.tree.tag_configure("odd",  background=C["card2"])
        self.row_count_lbl.config(text="Rows: {}".format(len(df)))

    # ── Sort ──────────────────────────────────────────────────────────────────
    def _sort(self, col):
        map_ = {
            "Sr":"sr_no","Date":"date","Time":"time",
            "Number Used":"number_used","Duration (sec)":"usage_sec",
            "Duration (min)":"usage_min","Billed":"billed_usage",
            "Free":"free_usage","Charged":"chargeable_usage","Amount":"amount"
        }
        dc = map_.get(col)
        if dc and self.filtered_df is not None and dc in self.filtered_df.columns:
            asc = not getattr(self,"_asc",True)
            self._asc = asc
            self.filtered_df = self.filtered_df.sort_values(dc, ascending=asc)
            self._populate_table(self.filtered_df)

    # ── Plotting ──────────────────────────────────────────────────────────────
    def _plot(self):
        if self.df is None:
            messagebox.showinfo("No Data", "Please load a CDR file first.")
            return

        df    = self.filtered_df
        gtype = self.graph_var.get()

        if self.canvas_widget:
            self.canvas_widget.get_tk_widget().destroy()
            self.canvas_widget = None
        plt.close("all")

        plt.style.use("dark_background")

        if gtype == "Dashboard (All Charts)":
            fig = plt.figure(figsize=(14, 8), facecolor=C["bg"])
            gs  = gridspec.GridSpec(2, 3, figure=fig, hspace=0.48, wspace=0.38)
            axes = [fig.add_subplot(gs[r,c]) for r in range(2) for c in range(3)]
            for ax in axes:
                ax.set_facecolor(C["card"])
                for sp in ax.spines.values():
                    sp.set_edgecolor(C["border"])
                ax.tick_params(colors=C["muted"], labelsize=8)

            self._chart_calls_per_day(df, axes[0])
            self._chart_top_count(df, axes[1])
            self._chart_top_duration(df, axes[2])
            self._chart_hourly(df, axes[3])
            self._chart_dur_dist(df, axes[4])
            self._chart_daily_talktime(df, axes[5])

        else:
            fig, ax = plt.subplots(figsize=(12, 5.5), facecolor=C["bg"])
            ax.set_facecolor(C["card"])
            for sp in ax.spines.values():
                sp.set_edgecolor(C["border"])
            ax.tick_params(colors=C["muted"])

            fn_map = {
                "Calls Per Day":                  self._chart_calls_per_day,
                "Top Contacts by Call Count":     self._chart_top_count,
                "Top Contacts by Total Duration": self._chart_top_duration,
                "Hourly Call Pattern":            self._chart_hourly,
                "Call Duration Distribution":     self._chart_dur_dist,
                "Daily Total Talk Time":          self._chart_daily_talktime,
            }
            fn = fn_map.get(gtype)
            if fn:
                fn(df, ax)

        fig.tight_layout(pad=1.5)
        self.current_fig = fig

        canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas_widget = canvas

    # ── Chart helpers ─────────────────────────────────────────────────────────
    def _chart_calls_per_day(self, df, ax):
        daily = df.groupby("date_only").size()
        ax.bar(range(len(daily)), daily.values,
               color=CHART_PALETTE[0], alpha=0.85, width=0.7)
        ax.set_xticks(range(len(daily)))
        ax.set_xticklabels([str(d) for d in daily.index],
                            rotation=45, ha="right", fontsize=7, color=C["muted"])
        ax.set_ylabel("Calls", color=C["muted"], fontsize=9)
        ax.set_title("Calls Per Day", color=C["accent"], fontsize=11, pad=8)
        ax.grid(axis="y", alpha=0.15)
        for i, v in enumerate(daily.values):
            ax.text(i, v + 0.05, str(v), ha="center", fontsize=7, color=C["text"])

    def _chart_top_count(self, df, ax):
        top    = df["number_used"].value_counts().head(9)
        labels = [short_num(n) for n in top.index]
        bars   = ax.barh(labels, top.values, color=CHART_PALETTE[:len(top)], alpha=0.85)
        ax.set_xlabel("Calls", color=C["muted"], fontsize=9)
        ax.set_title("Top Contacts - Call Count", color=C["accent"], fontsize=11, pad=8)
        ax.tick_params(colors=C["muted"])
        for bar, val in zip(bars, top.values):
            ax.text(bar.get_width()+0.1, bar.get_y()+bar.get_height()/2,
                    str(val), va="center", fontsize=7, color=C["text"])
        ax.grid(axis="x", alpha=0.15)

    def _chart_top_duration(self, df, ax):
        top    = df.groupby("number_used")["usage_sec"].sum().sort_values(ascending=False).head(9)
        labels = [short_num(n) for n in top.index]
        vals   = top.values / 60
        bars   = ax.barh(labels, vals, color=CHART_PALETTE[1:len(top)+1], alpha=0.85)
        ax.set_xlabel("Total Duration (min)", color=C["muted"], fontsize=9)
        ax.set_title("Top Contacts - Total Duration", color=C["accent"], fontsize=11, pad=8)
        ax.tick_params(colors=C["muted"])
        for bar, v in zip(bars, vals):
            ax.text(bar.get_width()+0.05, bar.get_y()+bar.get_height()/2,
                    "{:.1f}".format(v), va="center", fontsize=7, color=C["text"])
        ax.grid(axis="x", alpha=0.15)

    def _chart_hourly(self, df, ax):
        hourly = df.groupby("hour").size().reindex(range(24), fill_value=0)
        ax.fill_between(hourly.index, hourly.values, color=CHART_PALETTE[2], alpha=0.35)
        ax.plot(hourly.index, hourly.values, color=CHART_PALETTE[2],
                linewidth=2, marker="o", markersize=4)
        ax.set_xlabel("Hour of Day", color=C["muted"], fontsize=9)
        ax.set_ylabel("Calls", color=C["muted"], fontsize=9)
        ax.set_title("Hourly Call Pattern", color=C["accent"], fontsize=11, pad=8)
        ax.set_xticks(range(0, 24))
        ax.tick_params(colors=C["muted"], labelsize=7)
        ax.grid(alpha=0.15)

    def _chart_dur_dist(self, df, ax):
        ax.hist(df["usage_sec"].values, bins=20,
                color=CHART_PALETTE[3], alpha=0.8, edgecolor=C["border"])
        ax.set_xlabel("Duration (seconds)", color=C["muted"], fontsize=9)
        ax.set_ylabel("Number of Calls", color=C["muted"], fontsize=9)
        ax.set_title("Call Duration Distribution", color=C["accent"], fontsize=11, pad=8)
        ax.tick_params(colors=C["muted"])
        ax.grid(axis="y", alpha=0.15)

    def _chart_daily_talktime(self, df, ax):
        daily = df.groupby("date_only")["usage_sec"].sum() / 60
        ax.bar(range(len(daily)), daily.values,
               color=CHART_PALETTE[4], alpha=0.85, width=0.7)
        ax.set_xticks(range(len(daily)))
        ax.set_xticklabels([str(d) for d in daily.index],
                            rotation=45, ha="right", fontsize=7, color=C["muted"])
        ax.set_ylabel("Total Minutes", color=C["muted"], fontsize=9)
        ax.set_title("Daily Total Talk Time (min)", color=C["accent"], fontsize=11, pad=8)
        ax.grid(axis="y", alpha=0.15)
        for i, v in enumerate(daily.values):
            ax.text(i, v+0.1, "{:.1f}".format(v), ha="center",
                    fontsize=7, color=C["text"])

    # ── Save Graph ────────────────────────────────────────────────────────────
    def _save_graph(self):
        if self.current_fig is None:
            messagebox.showinfo("Nothing to Save", "Generate a graph first.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG","*.png"),("PDF","*.pdf"),("JPEG","*.jpg")]
        )
        if path:
            self.current_fig.savefig(path, dpi=150, bbox_inches="tight",
                                     facecolor=self.current_fig.get_facecolor())
            messagebox.showinfo("Saved", "Graph saved:\n{}".format(path))

    # ── Summary ───────────────────────────────────────────────────────────────
    def _update_summary(self):
        df = self.df
        if df is None:
            return
        lines = []
        lines.append("=" * 60)
        lines.append("         PHONE CDR SUMMARY REPORT")
        lines.append("=" * 60)
        lines.append("  Total Records       : {}".format(len(df)))
        lines.append("  Unique Numbers      : {}".format(df["number_used"].nunique()))

        dates = df["date_only"].dropna()
        if len(dates):
            lines.append("  Date Range          : {}  to  {}".format(dates.min(), dates.max()))
            lines.append("  Active Days         : {}".format(dates.nunique()))

        lines.append("")
        lines.append("  DURATION STATISTICS")
        lines.append("-" * 60)
        total_sec = df["usage_sec"].sum()
        pos       = df[df["usage_sec"] > 0]["usage_sec"]
        avg_sec   = pos.mean() if len(pos) else 0
        max_sec   = df["usage_sec"].max()
        min_sec   = pos.min() if len(pos) else 0
        lines.append("  Total Talk Time     : {:.2f} minutes  ({:.0f} sec)".format(total_sec/60, total_sec))
        lines.append("  Average Duration    : {:.1f} sec".format(avg_sec))
        lines.append("  Longest Call        : {:.0f} sec  ({:.2f} min)".format(max_sec, max_sec/60))
        lines.append("  Shortest Call       : {:.0f} sec".format(min_sec))

        lines.append("")
        lines.append("  TOP CONTACTS (by call frequency)")
        lines.append("-" * 60)
        for num, cnt in df["number_used"].value_counts().head(9).items():
            dur = df[df["number_used"] == num]["usage_sec"].sum()
            lines.append("  {:<16}  {:>3} calls    {:.1f} min total".format(
                str(num), cnt, dur/60))

        lines.append("")
        lines.append("  CALLS BY DATE")
        lines.append("-" * 60)
        daily = df.groupby("date_only").agg(
            calls=("sr_no","count"),
            total_min=("usage_sec", lambda x: x.sum()/60)
        )
        for d, row in daily.iterrows():
            lines.append("  {:<14}  {:>3} calls    {:.1f} min".format(
                str(d), int(row["calls"]), row["total_min"]))

        lines.append("")
        lines.append("  BUSIEST HOUR")
        lines.append("-" * 60)
        bh = df.groupby("hour").size().idxmax()
        lines.append("  Most calls at       : {:02d}:00 - {:02d}:59".format(bh, bh))
        lines.append("=" * 60)

        self._set_summary("\n".join(lines))

    def _set_summary(self, text):
        self.summary_text.config(state="normal")
        self.summary_text.delete("1.0","end")
        self.summary_text.insert("1.0", text)
        self.summary_text.config(state="disabled")

    # ── Cell Location Lookup Tab ──────────────────────────────────────────────
    def _build_location_tab(self):
        outer = tk.Frame(self.tab_location, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=16, pady=12)

        # ── Title ─────────────────────────────────────────────────────────────
        tk.Label(outer, text="Cell Tower Location Lookup",
                 font=("Segoe UI", 14, "bold"),
                 bg=C["bg"], fg=C["accent"]).pack(anchor="w")
        tk.Label(outer,
                 text="Enter MCC, MNC, LAC (Location Area Code) and Cell ID to find the tower location.",
                 font=("Segoe UI", 9), bg=C["bg"], fg=C["muted"]).pack(anchor="w", pady=(2,8))
        tk.Frame(outer, bg=C["border"], height=1).pack(fill="x", pady=(0,12))

        # ── Input Form ────────────────────────────────────────────────────────
        form_outer = tk.Frame(outer, bg=C["bg"])
        form_outer.pack(fill="x")

        # Left form panel
        form = tk.Frame(form_outer, bg=C["card"],
                        padx=20, pady=18,
                        highlightthickness=1, highlightbackground=C["border"])
        form.pack(side="left", fill="y", padx=(0,16))

        tk.Label(form, text="Network Identity",
                 font=("Segoe UI", 11, "bold"),
                 bg=C["card"], fg=C["accent2"]).grid(row=0, column=0, columnspan=2,
                                                      sticky="w", pady=(0,12))

        fields = [
            ("MCC  (Mobile Country Code)",  "mcc",     "405",  "India Jio = 405"),
            ("MNC  (Mobile Network Code)",  "mnc",     "861",  "Jio=861, Airtel=10, Vi=50"),
            ("LAC  (Location Area Code)",   "lac",     "25",   "From your CDR / SIM info"),
            ("Cell ID",                     "cell_id", "",     "From your CDR / SIM info"),
        ]

        self.loc_vars = {}
        for r, (label, key, default, hint) in enumerate(fields, start=1):
            tk.Label(form, text=label, font=("Segoe UI", 10),
                     bg=C["card"], fg=C["text"],
                     anchor="w", width=30).grid(row=r, column=0, sticky="w", pady=5)
            var = tk.StringVar(value=default)
            self.loc_vars[key] = var
            ent = tk.Entry(form, textvariable=var,
                           bg=C["card2"], fg=C["text"],
                           insertbackground=C["text"],
                           relief="flat", font=("Segoe UI", 11),
                           width=18,
                           highlightthickness=1,
                           highlightbackground=C["border"],
                           highlightcolor=C["accent"])
            ent.grid(row=r, column=1, sticky="w", padx=(12,0), pady=5)
            tk.Label(form, text=hint, font=("Segoe UI", 8),
                     bg=C["card"], fg=C["muted"]).grid(row=r, column=2,
                                                        sticky="w", padx=(10,0))

        # Radio type
        tk.Label(form, text="Radio Type", font=("Segoe UI", 10),
                 bg=C["card"], fg=C["text"],
                 anchor="w", width=30).grid(row=5, column=0, sticky="w", pady=5)
        radio_frame = tk.Frame(form, bg=C["card"])
        radio_frame.grid(row=5, column=1, sticky="w", padx=(12,0))
        self.radio_var = tk.StringVar(value="gsm")
        for rt in ["gsm", "wcdma", "lte"]:
            tk.Radiobutton(radio_frame, text=rt.upper(), variable=self.radio_var,
                           value=rt, bg=C["card"], fg=C["text"],
                           selectcolor=C["accent"], activebackground=C["card"],
                           font=("Segoe UI", 10)).pack(side="left", padx=6)

        # API selector
        tk.Label(form, text="Lookup Service", font=("Segoe UI", 10),
                 bg=C["card"], fg=C["text"],
                 anchor="w", width=30).grid(row=6, column=0, sticky="w", pady=5)
        self.api_var = tk.StringVar(value="OpenCelliD (API Key Required)")
        api_combo = ttk.Combobox(form, textvariable=self.api_var,
                                 values=["Mozilla Location Service (Free)",
                                         "OpenCelliD (API Key Required)"],
                                 state="readonly", font=("Segoe UI", 10), width=28)
        api_combo.grid(row=6, column=1, sticky="w", padx=(12,0))
        api_combo.bind("<<ComboboxSelected>>", self._toggle_api_key)

        # API key row (hidden by default)
        self.apikey_row = tk.Frame(form, bg=C["card"])
        self.apikey_row.grid(row=7, column=0, columnspan=3, sticky="w", pady=(4,0))
        tk.Label(self.apikey_row, text="OpenCelliD API Key",
                 font=("Segoe UI", 10), bg=C["card"], fg=C["text"],
                 width=30, anchor="w").pack(side="left")
        self.apikey_var = tk.StringVar(value="pk.b1bbdbda115504702bebadd63990035c")
        tk.Entry(self.apikey_row, textvariable=self.apikey_var,
                 bg=C["card2"], fg=C["text"], insertbackground=C["text"],
                 relief="flat", font=("Segoe UI", 11), width=28,
                 highlightthickness=1, highlightbackground=C["border"],
                 highlightcolor=C["accent"]).pack(side="left", padx=(12,0))
        self.apikey_row.grid()   # visible by default (OpenCelliD pre-selected)

        # Buttons
        btn_row = tk.Frame(form, bg=C["card"])
        btn_row.grid(row=8, column=0, columnspan=3, sticky="w", pady=(16,4))

        self.lookup_btn = tk.Button(btn_row, text="  Search Location",
                                    command=self._do_lookup,
                                    bg=C["accent"], fg="white", relief="flat",
                                    font=("Segoe UI", 11, "bold"),
                                    cursor="hand2", padx=18, pady=8)
        self.lookup_btn.pack(side="left")

        tk.Button(btn_row, text="Clear Fields",
                  command=self._clear_location,
                  bg=C["card2"], fg=C["muted"], relief="flat",
                  font=("Segoe UI", 10), cursor="hand2",
                  padx=12, pady=8).pack(side="left", padx=(10,0))

        # History quick-fill
        hist_frame = tk.Frame(form, bg=C["card"])
        hist_frame.grid(row=9, column=0, columnspan=3, sticky="w", pady=(8,0))
        tk.Label(hist_frame, text="Quick fill common India operators:",
                 font=("Segoe UI", 9), bg=C["card"], fg=C["muted"]).pack(side="left")
        for op_name, mcc, mnc in [("Jio","405","861"),("Airtel","404","10"),("Vi","404","50"),("BSNL","404","1")]:
            tk.Button(hist_frame, text=op_name,
                      command=lambda m=mcc, n=mnc: self._quick_fill(m, n),
                      bg=C["border"], fg=C["text"], relief="flat",
                      font=("Segoe UI", 9), cursor="hand2",
                      padx=8, pady=3).pack(side="left", padx=4)

        # ── Right result panel ────────────────────────────────────────────────
        result_panel = tk.Frame(form_outer, bg=C["bg"])
        result_panel.pack(side="left", fill="both", expand=True)

        tk.Label(result_panel, text="Location Result",
                 font=("Segoe UI", 11, "bold"),
                 bg=C["bg"], fg=C["accent2"]).pack(anchor="w")

        # Status label
        self.loc_status = tk.Label(result_panel, text="Enter details and click Search Location",
                                   font=("Segoe UI", 10), bg=C["bg"], fg=C["muted"],
                                   wraplength=380, justify="left")
        self.loc_status.pack(anchor="w", pady=(6,8))

        # Result cards
        self.loc_result_frame = tk.Frame(result_panel, bg=C["bg"])
        self.loc_result_frame.pack(fill="x")

        result_fields = [
            ("loc_lat",      "Latitude"),
            ("loc_lon",      "Longitude"),
            ("loc_accuracy", "Accuracy (meters)"),
            ("loc_address",  "Address / Area"),
            ("loc_operator", "Operator Info"),
        ]
        self.loc_display_vars = {}
        for key, label in result_fields:
            row_f = tk.Frame(self.loc_result_frame, bg=C["bg"])
            row_f.pack(fill="x", pady=3)
            tk.Label(row_f, text=label + ":", font=("Segoe UI", 9),
                     bg=C["bg"], fg=C["muted"], width=18, anchor="w").pack(side="left")
            var = tk.StringVar(value="—")
            tk.Label(row_f, textvariable=var, font=("Segoe UI", 10, "bold"),
                     bg=C["bg"], fg=C["text"], anchor="w").pack(side="left", padx=6)
            self.loc_display_vars[key] = var

        # Map link button
        self.map_btn = tk.Button(result_panel, text="Open in Google Maps",
                                 command=self._open_map,
                                 bg=C["success"], fg="white", relief="flat",
                                 font=("Segoe UI", 10), cursor="hand2",
                                 padx=14, pady=6)
        self.map_btn.pack(anchor="w", pady=(12,0))
        self.map_btn.config(state="disabled")

        self._last_lat = None
        self._last_lon = None

        # ── History log ───────────────────────────────────────────────────────
        tk.Frame(outer, bg=C["border"], height=1).pack(fill="x", pady=(16,8))
        tk.Label(outer, text="Lookup History",
                 font=("Segoe UI", 11, "bold"),
                 bg=C["bg"], fg=C["accent"]).pack(anchor="w")

        hist_cols = ("MCC","MNC","LAC","Cell ID","Radio","Latitude","Longitude",
                     "Accuracy (m)","Address")
        hist_tw = tk.Frame(outer, bg=C["bg"])
        hist_tw.pack(fill="both", expand=True, pady=(6,0))

        self.hist_tree = ttk.Treeview(hist_tw, columns=hist_cols,
                                       show="headings", style="CDR.Treeview",
                                       height=6)
        hist_widths = [50,50,70,80,55,90,90,90,260]
        for col, w in zip(hist_cols, hist_widths):
            self.hist_tree.heading(col, text=col)
            self.hist_tree.column(col, width=w, anchor="center", minwidth=40)

        hvsb = ttk.Scrollbar(hist_tw, orient="vertical",   command=self.hist_tree.yview)
        hhsb = ttk.Scrollbar(hist_tw, orient="horizontal", command=self.hist_tree.xview)
        self.hist_tree.configure(yscrollcommand=hvsb.set, xscrollcommand=hhsb.set)
        self.hist_tree.grid(row=0, column=0, sticky="nsew")
        hvsb.grid(row=0, column=1, sticky="ns")
        hhsb.grid(row=1, column=0, sticky="ew")
        hist_tw.rowconfigure(0, weight=1)
        hist_tw.columnconfigure(0, weight=1)

        tk.Button(outer, text="Clear History",
                  command=lambda: [self.hist_tree.delete(i) for i in self.hist_tree.get_children()],
                  bg=C["card2"], fg=C["muted"], relief="flat",
                  font=("Segoe UI", 9), cursor="hand2",
                  padx=10, pady=4).pack(anchor="e", pady=(6,0))

    def _toggle_api_key(self, _=None):
        if "OpenCelliD" in self.api_var.get():
            self.apikey_row.grid()
        else:
            self.apikey_row.grid_remove()

    def _quick_fill(self, mcc, mnc):
        self.loc_vars["mcc"].set(mcc)
        self.loc_vars["mnc"].set(mnc)

    def _clear_location(self):
        for k, v in self.loc_vars.items():
            v.set("")
        self.loc_vars["mcc"].set("405")
        self.loc_vars["mnc"].set("861")
        self.radio_var.set("gsm")
        for v in self.loc_display_vars.values():
            v.set("—")
        self.loc_status.config(text="Enter details and click Search Location",
                               fg=C["muted"])
        self.map_btn.config(state="disabled")
        self._last_lat = self._last_lon = None

    def _do_lookup(self):
        """Validate inputs then run lookup in a background thread."""
        mcc  = self.loc_vars["mcc"].get().strip()
        mnc  = self.loc_vars["mnc"].get().strip()
        lac  = self.loc_vars["lac"].get().strip()
        cid  = self.loc_vars["cell_id"].get().strip()

        if not all([mcc, mnc, lac, cid]):
            messagebox.showwarning("Missing Fields",
                "Please fill in MCC, MNC, LAC, and Cell ID before searching.")
            return
        try:
            int(mcc); int(mnc); int(lac); int(cid)
        except ValueError:
            messagebox.showerror("Invalid Input",
                "MCC, MNC, LAC and Cell ID must be numbers only.")
            return

        self.loc_status.config(text="Searching... please wait.", fg=C["warning"])
        self.lookup_btn.config(state="disabled", text="Searching...")
        for v in self.loc_display_vars.values():
            v.set("...")
        self.map_btn.config(state="disabled")

        t = threading.Thread(target=self._run_lookup,
                             args=(mcc, mnc, lac, cid), daemon=True)
        t.start()

    def _run_lookup(self, mcc, mnc, lac, cid):
        """Background thread: calls API, then schedules UI update."""
        try:
            use_opencellid = "OpenCelliD" in self.api_var.get()
            radio = self.radio_var.get()

            if use_opencellid:
                result = self._lookup_opencellid(mcc, mnc, lac, cid, radio)
            else:
                result = self._lookup_mozilla(mcc, mnc, lac, cid, radio)

            # Reverse geocode if we got coordinates
            if result.get("lat") and result.get("lon"):
                addr = self._reverse_geocode(result["lat"], result["lon"])
                result["address"] = addr

            self.root.after(0, self._show_location_result, result)

        except Exception as e:
            self.root.after(0, self._show_location_error, str(e))

    def _lookup_mozilla(self, mcc, mnc, lac, cid, radio):
        """Query Mozilla Location Service (no API key needed)."""
        payload = json.dumps({
            "cell": [{
                "radioType":          radio,
                "mobileCountryCode":  int(mcc),
                "mobileNetworkCode":  int(mnc),
                "locationAreaCode":   int(lac),
                "cellId":             int(cid)
            }]
        }).encode("utf-8")

        req = urlreq.Request(
            "https://location.services.mozilla.com/v1/geolocate?key=test",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urlreq.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())

        loc = data.get("location", {})
        return {
            "lat":      loc.get("lat"),
            "lon":      loc.get("lng"),
            "accuracy": data.get("accuracy"),
            "source":   "Mozilla Location Service",
        }

    def _lookup_opencellid(self, mcc, mnc, lac, cid, radio):
        """Query Unwired Labs / OpenCelliD API with the stored token."""
        api_key = self.apikey_var.get().strip()
        if not api_key:
            raise ValueError("Please enter your OpenCelliD API key.")

        # Try Unwired Labs API first (uses same pk.* token format)
        payload = json.dumps({
            "token":  api_key,
            "radio":  radio,
            "mcc":    int(mcc),
            "mnc":    int(mnc),
            "cells":  [{"lac": int(lac), "cid": int(cid)}],
            "address": 1
        }).encode("utf-8")

        req = urlreq.Request(
            "https://us1.unwiredlabs.com/v2/process.php",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            with urlreq.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode()

            # Guard: make sure we got JSON
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                raise ValueError("Unexpected response from server:\n{}".format(raw[:200]))

            if data.get("status") == "ok":
                # address field can be a dict OR a plain string depending on API version
                addr_field = data.get("address", "")
                if isinstance(addr_field, dict):
                    address = addr_field.get("display_name") or addr_field.get("city") or ""
                else:
                    address = str(addr_field) if addr_field else ""

                return {
                    "lat":      data.get("lat"),
                    "lon":      data.get("lon"),
                    "accuracy": data.get("accuracy"),
                    "address":  address,
                    "source":   "Unwired Labs / OpenCelliD",
                    "operator": "MCC:{} MNC:{} | {} {}".format(
                                    mcc, mnc, radio.upper(),
                                    "Band40" if radio == "lte" else ""),
                }
            else:
                msg = data.get("message") or data.get("error") or "Lookup failed — cell not found in database"
                raise ValueError(msg)

        except urlreq.URLError as e:
            # Fallback: classic OpenCelliD endpoint
            url = ("https://opencellid.org/cell/get"
                   "?key={}&mcc={}&mnc={}&lac={}&cellid={}&format=json"
                   .format(api_key, mcc, mnc, lac, cid))
            try:
                req2 = urlreq.Request(url, headers={"User-Agent": "CDRAnalyzer/1.0"})
                with urlreq.urlopen(req2, timeout=10) as resp:
                    raw2 = resp.read().decode()
                try:
                    data2 = json.loads(raw2)
                except json.JSONDecodeError:
                    raise ValueError("OpenCelliD returned unexpected data:\n{}".format(raw2[:200]))
                if "error" in data2:
                    raise ValueError("OpenCelliD: {}".format(data2["error"]))
                return {
                    "lat":      data2.get("lat"),
                    "lon":      data2.get("lon"),
                    "accuracy": data2.get("range", "N/A"),
                    "source":   "OpenCelliD (fallback)",
                    "operator": "MCC:{} MNC:{}".format(mcc, mnc),
                }
            except Exception as e2:
                raise ValueError("Both APIs failed.\nUnwired: {}\nOpenCelliD: {}".format(e, e2))

    def _reverse_geocode(self, lat, lon):
        """Convert lat/lon to human-readable address via Nominatim."""
        url = ("https://nominatim.openstreetmap.org/reverse"
               "?lat={}&lon={}&format=json".format(lat, lon))
        req = urlreq.Request(url, headers={"User-Agent": "CDRAnalyzer/1.0"})
        try:
            with urlreq.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode())
            addr = data.get("display_name", "")
            # Shorten: keep first 3 parts
            parts = addr.split(",")
            return ", ".join(p.strip() for p in parts[:4])
        except Exception:
            return "Address lookup failed"

    def _show_location_result(self, result):
        """Update UI with lookup result (called on main thread)."""
        lat = result.get("lat")
        lon = result.get("lon")
        acc = result.get("accuracy")
        addr = result.get("address", "—")
        src  = result.get("source", "")

        if lat is None or lon is None:
            self._show_location_error("No location data returned.\n"
                                      "The cell tower may not be in the database.")
            return

        self._last_lat = lat
        self._last_lon = lon

        self.loc_display_vars["loc_lat"].set("{:.6f}".format(float(lat)))
        self.loc_display_vars["loc_lon"].set("{:.6f}".format(float(lon)))
        self.loc_display_vars["loc_accuracy"].set(
            "{} m".format(int(float(acc))) if acc not in (None,"N/A") else "N/A")
        self.loc_display_vars["loc_address"].set(addr or "—")
        self.loc_display_vars["loc_operator"].set(
            "MCC:{} MNC:{} | via {}".format(
                self.loc_vars["mcc"].get(),
                self.loc_vars["mnc"].get(), src))

        self.loc_status.config(
            text="Location found successfully!",
            fg=C["success"])
        self.map_btn.config(state="normal")
        self.lookup_btn.config(state="normal", text="  Search Location")

        # Add to history
        mcc = self.loc_vars["mcc"].get()
        mnc = self.loc_vars["mnc"].get()
        lac = self.loc_vars["lac"].get()
        cid = self.loc_vars["cell_id"].get()
        radio = self.radio_var.get()
        idx = len(self.hist_tree.get_children())
        tag = "even" if idx % 2 == 0 else "odd"
        self.hist_tree.insert("", "end",
            values=(mcc, mnc, lac, cid, radio.upper(),
                    "{:.5f}".format(float(lat)),
                    "{:.5f}".format(float(lon)),
                    "{} m".format(int(float(acc))) if acc not in (None,"N/A") else "N/A",
                    addr),
            tags=(tag,))
        self.hist_tree.tag_configure("even", background=C["card"])
        self.hist_tree.tag_configure("odd",  background=C["card2"])

    def _show_location_error(self, msg):
        """Show error in UI (called on main thread)."""
        self.loc_status.config(
            text="Error: {}".format(msg),
            fg=C["danger"])
        self.lookup_btn.config(state="normal", text="  Search Location")
        for v in self.loc_display_vars.values():
            v.set("—")

    def _open_map(self):
        """Open Google Maps in browser with the found coordinates."""
        if self._last_lat and self._last_lon:
            import webbrowser
            url = "https://www.google.com/maps?q={},{}".format(
                self._last_lat, self._last_lon)
            webbrowser.open(url)

    # ── Clear ─────────────────────────────────────────────────────────────────
    def _clear(self):
        self.df = self.filtered_df = None
        self.lbl_file.config(text="No file loaded", fg=C["muted"])
        for row in self.tree.get_children():
            self.tree.delete(row)
        self.row_count_lbl.config(text="Rows: 0")
        for k in self.stat_vars:
            self.stat_vars[k].set("0")
        self._set_summary("Load a CDR file to generate the summary report.")
        if self.canvas_widget:
            self.canvas_widget.get_tk_widget().destroy()
            self.canvas_widget = None
        self.current_fig = None
        plt.close("all")


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    CDRApp(root)
    root.mainloop()
