from __future__ import annotations

import json
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .fetcher import FetchError, fetch_page_info, head_request, normalize_url, raw_preview, validate_url
from .models import LinkItem, PageInfo
from .storage import DEFAULT_DATA_FILE, export_items, import_items, load_items, save_items


class LinkInspectorApp:
    def __init__(self, root: tk.Tk, data_file: str | Path | None = None) -> None:
        self.root = root
        self.data_file = Path(data_file) if data_file else DEFAULT_DATA_FILE

        self.items: list[LinkItem] = load_items(self.data_file)
        self.current_info: PageInfo | None = None

        self.url_var = tk.StringVar()
        self.name_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready")

        self.saved_listbox: tk.Listbox
        self.links_listbox: tk.Listbox
        self.info_text: tk.Text
        self.output_text: tk.Text

        self._build_ui()
        self._refresh_saved_list()
        self.log("INFO", f"Loaded {len(self.items)} saved item(s) from {self.data_file.resolve()}")

    def _build_ui(self) -> None:
        self.root.title("Link Inspector Studio")
        self.root.geometry("1200x760")
        self.root.minsize(980, 620)

        container = ttk.Frame(self.root, padding=10)
        container.pack(fill=tk.BOTH, expand=True)

        inputs_frame = ttk.LabelFrame(container, text="Inputs")
        inputs_frame.pack(fill=tk.X, pady=(0, 8))
        inputs_frame.columnconfigure(1, weight=1)
        inputs_frame.columnconfigure(3, weight=1)

        ttk.Label(inputs_frame, text="URL").grid(row=0, column=0, sticky="w", padx=6, pady=6)
        url_entry = ttk.Entry(inputs_frame, textvariable=self.url_var)
        url_entry.grid(row=0, column=1, sticky="ew", padx=6, pady=6)
        url_entry.bind("<Return>", self._event_grab_info)

        ttk.Label(inputs_frame, text="Item Name").grid(row=0, column=2, sticky="w", padx=6, pady=6)
        name_entry = ttk.Entry(inputs_frame, textvariable=self.name_var)
        name_entry.grid(row=0, column=3, sticky="ew", padx=6, pady=6)

        tools_row = ttk.Frame(container)
        tools_row.pack(fill=tk.X, pady=(0, 8))
        tools_row.columnconfigure(0, weight=1)
        tools_row.columnconfigure(1, weight=1)

        main_tools = ttk.LabelFrame(tools_row, text="Main Tools")
        main_tools.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        debug_tools = ttk.LabelFrame(tools_row, text="Debug Tools")
        debug_tools.grid(row=0, column=1, sticky="ew", padx=(4, 0))

        for i in range(4):
            main_tools.columnconfigure(i, weight=1)
            debug_tools.columnconfigure(i, weight=1)

        ttk.Button(main_tools, text="Grab Info", command=self.on_grab_info).grid(row=0, column=0, sticky="ew", padx=4, pady=5)
        ttk.Button(main_tools, text="Save Item", command=self.on_save_item).grid(row=0, column=1, sticky="ew", padx=4, pady=5)
        ttk.Button(main_tools, text="Open Link", command=self.on_open_link).grid(row=0, column=2, sticky="ew", padx=4, pady=5)
        ttk.Button(main_tools, text="Remove Saved", command=self.on_remove_saved).grid(row=0, column=3, sticky="ew", padx=4, pady=5)
        ttk.Button(main_tools, text="Import JSON", command=self.on_import_items).grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 5))
        ttk.Button(main_tools, text="Export JSON", command=self.on_export_items).grid(row=1, column=1, sticky="ew", padx=4, pady=(0, 5))
        ttk.Button(main_tools, text="Reload Saved", command=self.on_reload_saved).grid(row=1, column=2, sticky="ew", padx=4, pady=(0, 5))
        ttk.Button(main_tools, text="Clear Fields", command=self.on_clear_fields).grid(row=1, column=3, sticky="ew", padx=4, pady=(0, 5))

        ttk.Button(debug_tools, text="Validate URL", command=self.on_debug_validate).grid(row=0, column=0, sticky="ew", padx=4, pady=5)
        ttk.Button(debug_tools, text="HEAD Request", command=self.on_debug_head).grid(row=0, column=1, sticky="ew", padx=4, pady=5)
        ttk.Button(debug_tools, text="Raw Preview", command=self.on_debug_preview).grid(row=0, column=2, sticky="ew", padx=4, pady=5)
        ttk.Button(debug_tools, text="Clear Output", command=self.on_clear_output).grid(row=0, column=3, sticky="ew", padx=4, pady=5)

        body = ttk.Panedwindow(container, orient=tk.HORIZONTAL)
        body.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(body, padding=(0, 0, 8, 0))
        right = ttk.Frame(body)
        body.add(left, weight=1)
        body.add(right, weight=3)

        saved_frame = ttk.LabelFrame(left, text="Saved Items / Links")
        saved_frame.pack(fill=tk.BOTH, expand=True)
        saved_frame.columnconfigure(0, weight=1)
        saved_frame.rowconfigure(0, weight=1)

        self.saved_listbox = tk.Listbox(saved_frame, exportselection=False)
        self.saved_listbox.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        self.saved_listbox.bind("<<ListboxSelect>>", self._event_select_saved)
        self.saved_listbox.bind("<Double-Button-1>", self._event_open_saved)

        saved_scroll = ttk.Scrollbar(saved_frame, orient=tk.VERTICAL, command=self.saved_listbox.yview)
        saved_scroll.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=6)
        self.saved_listbox.config(yscrollcommand=saved_scroll.set)

        right_split = ttk.Panedwindow(right, orient=tk.VERTICAL)
        right_split.pack(fill=tk.BOTH, expand=True)

        info_tabs = ttk.Notebook(right_split)
        output_frame = ttk.LabelFrame(right_split, text="Output Terminal")
        right_split.add(info_tabs, weight=2)
        right_split.add(output_frame, weight=1)

        info_tab = ttk.Frame(info_tabs)
        links_tab = ttk.Frame(info_tabs)
        info_tabs.add(info_tab, text="Link Info")
        info_tabs.add(links_tab, text="Discovered Links")

        info_tab.columnconfigure(0, weight=1)
        info_tab.rowconfigure(0, weight=1)
        self.info_text = tk.Text(info_tab, wrap=tk.WORD)
        self.info_text.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        info_scroll = ttk.Scrollbar(info_tab, orient=tk.VERTICAL, command=self.info_text.yview)
        info_scroll.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=6)
        self.info_text.config(yscrollcommand=info_scroll.set, state=tk.DISABLED)

        links_tab.columnconfigure(0, weight=1)
        links_tab.rowconfigure(0, weight=1)
        self.links_listbox = tk.Listbox(links_tab, exportselection=False)
        self.links_listbox.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        self.links_listbox.bind("<Double-Button-1>", self._event_open_discovered_link)
        links_scroll = ttk.Scrollbar(links_tab, orient=tk.VERTICAL, command=self.links_listbox.yview)
        links_scroll.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=6)
        self.links_listbox.config(yscrollcommand=links_scroll.set)

        output_frame.columnconfigure(0, weight=1)
        output_frame.rowconfigure(0, weight=1)
        self.output_text = tk.Text(
            output_frame,
            wrap=tk.WORD,
            background="#141414",
            foreground="#f0f0f0",
            insertbackground="#f0f0f0",
        )
        self.output_text.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        output_scroll = ttk.Scrollbar(output_frame, orient=tk.VERTICAL, command=self.output_text.yview)
        output_scroll.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=6)
        self.output_text.config(yscrollcommand=output_scroll.set, state=tk.DISABLED)
        self.output_text.tag_configure("INFO", foreground="#9cdcfe")
        self.output_text.tag_configure("ERROR", foreground="#ff7b72")
        self.output_text.tag_configure("DEBUG", foreground="#f4d58d")

        status_bar = ttk.Label(container, textvariable=self.status_var, anchor="w")
        status_bar.pack(fill=tk.X, pady=(8, 0))

    def _set_info_text(self, content: str) -> None:
        self.info_text.config(state=tk.NORMAL)
        self.info_text.delete("1.0", tk.END)
        self.info_text.insert(tk.END, content.strip() + "\n")
        self.info_text.config(state=tk.DISABLED)

    def _set_status(self, message: str) -> None:
        self.status_var.set(message)
        self.root.update_idletasks()

    def log(self, level: str, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] {level.upper():<5} {message}\n"
        self.output_text.config(state=tk.NORMAL)
        self.output_text.insert(tk.END, line, level.upper())
        self.output_text.see(tk.END)
        self.output_text.config(state=tk.DISABLED)

    def _event_grab_info(self, _: tk.Event) -> None:
        self.on_grab_info()

    def _event_select_saved(self, _: tk.Event) -> None:
        self.on_select_saved()

    def _event_open_saved(self, _: tk.Event) -> None:
        self.on_open_link(from_saved_list=True)

    def _event_open_discovered_link(self, _: tk.Event) -> None:
        selection = self.links_listbox.curselection()
        if not selection:
            return
        url = self.links_listbox.get(selection[0])
        if not url.startswith(("http://", "https://")):
            return
        self.url_var.set(url)
        webbrowser.open(url)
        self.log("DEBUG", f"Opened discovered link: {url}")

    def _refresh_saved_list(self) -> None:
        self.saved_listbox.delete(0, tk.END)
        for item in self.items:
            self.saved_listbox.insert(tk.END, f"{item.name}  |  {item.url}")

    def _persist_items(self) -> None:
        save_items(self.items, self.data_file)

    def _selected_saved_index(self) -> int | None:
        selection = self.saved_listbox.curselection()
        if not selection:
            return None
        return selection[0]

    def _render_page_info(self, page_info: PageInfo) -> None:
        self._set_info_text(page_info.to_display_text())
        self.links_listbox.delete(0, tk.END)
        if page_info.discovered_links:
            for link in page_info.discovered_links:
                self.links_listbox.insert(tk.END, link)
        else:
            self.links_listbox.insert(tk.END, "(No links discovered.)")

    def _render_saved_item(self, item: LinkItem) -> None:
        lines = [
            f"Saved Item: {item.name}",
            f"URL: {item.url}",
            f"Created: {item.created_at}",
            "",
            "Metadata:",
            json.dumps(item.metadata or {}, indent=2) if item.metadata else "{}",
        ]
        self._set_info_text("\n".join(lines))
        self.links_listbox.delete(0, tk.END)
        self.links_listbox.insert(tk.END, item.url)

    def on_grab_info(self) -> None:
        raw_url = self.url_var.get().strip()
        if not raw_url:
            messagebox.showwarning("Missing URL", "Enter a link first.")
            return

        self._set_status("Fetching link info...")
        self.log("INFO", f"Fetching: {raw_url}")

        try:
            page_info = fetch_page_info(raw_url)
        except FetchError as exc:
            self._set_status("Fetch failed")
            self.log("ERROR", f"Failed to fetch link info: {exc}")
            messagebox.showerror("Fetch Failed", str(exc))
            return

        self.current_info = page_info
        self.url_var.set(page_info.final_url)
        if not self.name_var.get().strip():
            self.name_var.set(page_info.title if page_info.title != "No title found" else page_info.final_url)
        self._render_page_info(page_info)
        self._set_status(f"Fetched {page_info.status_code} from {page_info.final_url}")
        self.log("INFO", f"Success: {page_info.status_code} in {page_info.elapsed_ms} ms")

    def on_save_item(self) -> None:
        raw_url = self.url_var.get().strip()
        if not raw_url and self.current_info:
            raw_url = self.current_info.final_url

        if not raw_url:
            messagebox.showwarning("Missing URL", "Grab info or enter a link before saving.")
            return

        try:
            url = normalize_url(raw_url)
        except FetchError as exc:
            self.log("ERROR", f"Cannot save invalid URL: {exc}")
            messagebox.showerror("Invalid URL", str(exc))
            return

        name = self.name_var.get().strip() or (self.current_info.title if self.current_info else url)
        metadata: dict[str, str | int] = {}
        if self.current_info:
            metadata = {
                "status_code": self.current_info.status_code,
                "title": self.current_info.title,
                "final_url": self.current_info.final_url,
                "content_type": self.current_info.content_type,
            }

        existing_index = None
        for idx, item in enumerate(self.items):
            if item.url == url:
                existing_index = idx
                break

        if existing_index is None:
            self.items.append(LinkItem(name=name, url=url, metadata=metadata))
            action = "Saved"
        else:
            existing = self.items[existing_index]
            self.items[existing_index] = LinkItem(
                name=name,
                url=url,
                created_at=existing.created_at,
                notes=existing.notes,
                metadata=metadata or existing.metadata,
            )
            action = "Updated"

        self._persist_items()
        self._refresh_saved_list()
        self._set_status(f"{action} item: {name}")
        self.log("INFO", f"{action} item '{name}'")

    def on_select_saved(self) -> None:
        idx = self._selected_saved_index()
        if idx is None or idx >= len(self.items):
            return
        item = self.items[idx]
        self.url_var.set(item.url)
        self.name_var.set(item.name)
        self._render_saved_item(item)
        self.log("DEBUG", f"Selected saved item: {item.name}")

    def on_open_link(self, from_saved_list: bool = False) -> None:
        url = ""
        if from_saved_list:
            idx = self._selected_saved_index()
            if idx is not None and idx < len(self.items):
                url = self.items[idx].url
        if not url:
            url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Missing URL", "There is no link to open.")
            return

        try:
            normalized = normalize_url(url)
        except FetchError as exc:
            self.log("ERROR", f"Cannot open URL: {exc}")
            messagebox.showerror("Invalid URL", str(exc))
            return

        webbrowser.open(normalized)
        self.log("INFO", f"Opened in browser: {normalized}")

    def on_remove_saved(self) -> None:
        idx = self._selected_saved_index()
        if idx is None:
            messagebox.showwarning("No Selection", "Select a saved item to remove.")
            return

        item = self.items[idx]
        if not messagebox.askyesno("Remove Saved Item", f"Delete '{item.name}' from saved items?"):
            return

        del self.items[idx]
        self._persist_items()
        self._refresh_saved_list()
        self._set_status(f"Removed item: {item.name}")
        self.log("INFO", f"Removed saved item '{item.name}'")

    def on_import_items(self) -> None:
        path = filedialog.askopenfilename(
            title="Import Saved Items",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
        )
        if not path:
            return

        incoming = import_items(path)
        if not incoming:
            self.log("ERROR", "No valid items found in selected import file.")
            messagebox.showwarning("No Items Imported", "No valid items were found in that file.")
            return

        by_url: dict[str, LinkItem] = {item.url: item for item in self.items}
        for item in incoming:
            by_url[item.url] = item
        self.items = list(by_url.values())
        self._persist_items()
        self._refresh_saved_list()
        self._set_status(f"Imported {len(incoming)} item(s)")
        self.log("INFO", f"Imported {len(incoming)} item(s) from {path}")

    def on_export_items(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Export Saved Items",
            defaultextension=".json",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
        )
        if not path:
            return

        export_items(self.items, path)
        self._set_status(f"Exported {len(self.items)} item(s)")
        self.log("INFO", f"Exported {len(self.items)} item(s) to {path}")

    def on_reload_saved(self) -> None:
        self.items = load_items(self.data_file)
        self._refresh_saved_list()
        self._set_status(f"Reloaded {len(self.items)} item(s)")
        self.log("INFO", f"Reloaded saved items from {self.data_file.resolve()}")

    def on_clear_fields(self) -> None:
        self.url_var.set("")
        self.name_var.set("")
        self.current_info = None
        self._set_info_text("No item loaded.")
        self.links_listbox.delete(0, tk.END)
        self._set_status("Fields cleared")
        self.log("DEBUG", "Cleared current fields.")

    def on_debug_validate(self) -> None:
        valid, message = validate_url(self.url_var.get())
        if valid:
            self.log("DEBUG", message)
            self._set_status("URL validation passed")
        else:
            self.log("ERROR", message)
            self._set_status("URL validation failed")

    def on_debug_head(self) -> None:
        raw_url = self.url_var.get().strip()
        if not raw_url:
            messagebox.showwarning("Missing URL", "Enter a link first.")
            return

        self.log("DEBUG", f"Running HEAD request: {raw_url}")
        try:
            result = head_request(raw_url)
        except FetchError as exc:
            self.log("ERROR", f"HEAD request failed: {exc}")
            self._set_status("HEAD request failed")
            return

        self.log(
            "DEBUG",
            (
                f"HEAD status={result['status_code']} final={result['final_url']} "
                f"type={result['content_type']} length={result['content_length']} server={result['server']}"
            ),
        )
        self._set_status("HEAD request complete")

    def on_debug_preview(self) -> None:
        raw_url = self.url_var.get().strip()
        if not raw_url:
            messagebox.showwarning("Missing URL", "Enter a link first.")
            return

        self.log("DEBUG", f"Getting raw preview for: {raw_url}")
        try:
            preview = raw_preview(raw_url)
        except FetchError as exc:
            self.log("ERROR", f"Raw preview failed: {exc}")
            self._set_status("Raw preview failed")
            return

        self.log("DEBUG", f"Raw preview:\n{preview}")
        self._set_status("Raw preview complete")

    def on_clear_output(self) -> None:
        self.output_text.config(state=tk.NORMAL)
        self.output_text.delete("1.0", tk.END)
        self.output_text.config(state=tk.DISABLED)
        self._set_status("Output cleared")


def run_app() -> None:
    root = tk.Tk()
    LinkInspectorApp(root)
    root.mainloop()
