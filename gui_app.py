"""Optional standard-library Tk desktop shell. Explicit launch only."""
from gui_model import Dashboard,SECTIONS
LABELS=dict(zip(SECTIONS,("中央控制台","開發任務","工作站","AI 協作會議室","帳號與額度","歷史紀錄")))
def launch():
    import tkinter as tk
    from tkinter import ttk
    root=tk.Tk()
    root.title("AI-Dev-Lab OSS")
    root.geometry("960x600")
    model=Dashboard()
    nav=ttk.Frame(root,padding=16)
    nav.pack(side="left",fill="y")
    panel=ttk.Frame(root,padding=24)
    panel.pack(side="left",fill="both",expand=True)
    title=ttk.Label(panel,font=("TkDefaultFont",18))
    title.pack(anchor="w")
    status=ttk.Label(panel,text="示範模式｜未連接工作站或 AI 服務")
    status.pack(anchor="w",pady=12)
    def show(section):
        view=model.view(section)
        title.configure(text=LABELS[view["section"]])
    for section in SECTIONS:
        ttk.Button(nav,text=LABELS[section],command=lambda s=section:show(s)).pack(fill="x",pady=4)
    show("overview")
    root.mainloop()
if __name__=="__main__":
    launch()
