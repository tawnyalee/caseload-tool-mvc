# src/views/dashboard_view.py
import customtkinter as ctk
import tkinter.messagebox as messagebox
from src.services import html_richtext as rt
from src.services.outlook_signature_provider import NO_SIGNATURES_FOUND, get_signature_names_or_fallback
from src.views.filter_row import FilterRow, describe_condition, live_field_values
from src.views.merge_field_picker import create_merge_field_menu

OA_DIRECT_SAVE_WARNING = (
    'This works best when "Save notes directly to Salesforce (faster)" is on in ⚙ Settings.'
)


class DashboardView(ctk.CTkFrame):
    """Four sections, top to bottom: Welcome Emails, Task Emails, Run Action
    Batch, then Send Email to All Students (with an identical note section to a regular
    Action's note step - not a separate dialog, per developer feedback
    after manual testing). Batch sits right under Welcome Emails, above the
    much longer ad-hoc email section, so it's never scrolled out of view -
    also feedback from manual testing."""

    def __init__(self, master=None, controller=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.controller = controller
        self._link_urls = {}

        title = ctk.CTkLabel(self, text="📊 Dashboard", font=ctk.CTkFont(size=20, weight="bold"))
        title.pack(anchor="w", padx=20, pady=(20, 10))

        self.scrollable_container = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scrollable_container.pack(fill="both", expand=True, padx=5, pady=5)

        # --- Section 1: Welcome Emails ---
        self._build_section_header("✉️ Welcome Emails")
        self.btn_send_welcome = ctk.CTkButton(
            self.scrollable_container,
            text="✉️ Send Welcome Emails",
            height=40,
            font=ctk.CTkFont(weight="bold"),
            command=self._on_send_welcome_clicked,
        )
        self.btn_send_welcome.pack(anchor="w", padx=20, pady=(0, 10))

        self._build_divider()

        # --- Section 2: Task Emails ---
        self._build_section_header("🎯 Task Emails")
        task_row = ctk.CTkFrame(self.scrollable_container, fg_color="transparent")
        task_row.pack(anchor="w", padx=20, pady=(0, 4))
        self.btn_send_task_emails = ctk.CTkButton(
            task_row,
            text="🎯 Send Task Emails",
            height=40,
            font=ctk.CTkFont(weight="bold"),
            command=self._on_send_task_emails_clicked,
        )
        self.btn_send_task_emails.pack(side="left", padx=(0, 12))
        ctk.CTkLabel(task_row, text="Days to look back:").pack(side="left", padx=(0, 6))
        self.task_days_entry = ctk.CTkEntry(task_row, width=60, placeholder_text="1")
        self.task_days_entry.pack(side="left")
        task_hint = ctk.CTkLabel(
            self.scrollable_container,
            text=(
                "Leave the days blank for tasks passed yesterday. After time off, "
                "enter the number of days: 3 on a Monday covers Friday through Sunday."
            ),
            font=ctk.CTkFont(size=11),
            text_color="gray",
            wraplength=500,
            justify="left",
        )
        task_hint.pack(anchor="w", padx=20, pady=(0, 10))
        # OA passes only show in Salesforce's Essential Actions list
        # (developer's design, 2026-11-04: below Send Task Emails).
        self.btn_send_oa_emails = ctk.CTkButton(
            self.scrollable_container,
            text="🎓 Send OA Emails",
            height=40,
            font=ctk.CTkFont(weight="bold"),
            command=self._on_send_oa_emails_clicked,
        )
        self.btn_send_oa_emails.pack(anchor="w", padx=20, pady=(0, 4))
        ctk.CTkLabel(
            self.scrollable_container,
            text=(
                "Emails students who passed an OA, from Salesforce's Essential Actions list, "
                "and closes each one with a note."
            ),
            font=ctk.CTkFont(size=11),
            text_color="gray",
            wraplength=500,
            justify="left",
        ).pack(anchor="w", padx=20, pady=(0, 2))
        # Developer, 2026-11-17: the form route is the weaker one.
        ctk.CTkLabel(
            self.scrollable_container,
            text=OA_DIRECT_SAVE_WARNING,
            font=ctk.CTkFont(size=11),
            text_color=("#9a6700", "#d4a72c"),
            wraplength=500,
            justify="left",
        ).pack(anchor="w", padx=20, pady=(0, 10))

        self._build_divider()

        # --- Section 3: Run Action Batch ---
        self._build_section_header("🗂️ Run Action Batch")
        batch_hint = ctk.CTkLabel(
            self.scrollable_container,
            text=(
                "To run multiple actions in one batch, select the actions "
                "you'd like to run and arrange the order, then confirm "
                "before clicking Run."
            ),
            font=ctk.CTkFont(size=11),
            text_color="gray",
            wraplength=500,
            justify="left",
        )
        batch_hint.pack(anchor="w", padx=20, pady=(0, 8))
        self.btn_run_batch = ctk.CTkButton(
            self.scrollable_container,
            text="🗂️ Run Action Batch",
            height=40,
            font=ctk.CTkFont(weight="bold"),
            command=self._on_run_batch_clicked,
        )
        self.btn_run_batch.pack(anchor="w", padx=20, pady=(0, 20))

        self._build_divider()

        # --- Section 4: Ad-hoc Email (inline, not a modal; renamed from
        # "Send Email to All Students" by the developer, 2026-12-20) ---
        self._build_section_header("📢 Ad-hoc Email")
        signature_provider = getattr(controller, "signature_provider", None)
        self._build_ad_hoc_email_section(get_signature_names_or_fallback(signature_provider))

    # =========================================================================
    # LAYOUT HELPERS
    # =========================================================================
    def _build_section_header(self, text: str) -> None:
        lbl = ctk.CTkLabel(self.scrollable_container, text=text, font=ctk.CTkFont(size=16, weight="bold"))
        lbl.pack(anchor="w", padx=20, pady=(10, 8))

    def _build_divider(self) -> None:
        divider = ctk.CTkFrame(self.scrollable_container, height=2, fg_color=("gray70", "gray30"))
        divider.pack(fill="x", padx=20, pady=15)

    def _build_ad_hoc_email_section(self, signature_names) -> None:
        c = self.scrollable_container
        self._build_ad_hoc_filters(c)

        ctk.CTkLabel(c, text="Subject", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(0, 2))
        subject_row = ctk.CTkFrame(c, fg_color="transparent")
        subject_row.pack(anchor="w", padx=20, pady=(0, 10))
        self.adhoc_subject = ctk.CTkEntry(subject_row, placeholder_text="e.g., Class Canceled Today", width=400)
        self.adhoc_subject.pack(side="left")
        self.adhoc_subject_merge_field_menu = create_merge_field_menu(subject_row, self.adhoc_subject)
        self.adhoc_subject_merge_field_menu.pack(side="left", padx=(5, 0))

        ctk.CTkLabel(c, text="Select Outlook Signature:", font=ctk.CTkFont(weight="bold")).pack(
            anchor="w", padx=20, pady=(0, 2)
        )
        self.adhoc_signature_dropdown = ctk.CTkComboBox(
            c, values=signature_names or [NO_SIGNATURES_FOUND], width=220
        )
        self.adhoc_signature_dropdown.pack(anchor="w", padx=20, pady=(0, 10))

        toolbar = ctk.CTkFrame(c, fg_color="transparent")
        toolbar.pack(fill="x", padx=20, pady=(0, 5))

        self.adhoc_btn_bold = ctk.CTkButton(
            toolbar, text="B", width=30, font=ctk.CTkFont(weight="bold"), command=self._on_adhoc_bold_click
        )
        self.adhoc_btn_bold.pack(side="left", padx=(0, 2))
        self.adhoc_btn_italic = ctk.CTkButton(
            toolbar, text="I", width=30, font=ctk.CTkFont(slant="italic"), command=self._on_adhoc_italic_click
        )
        self.adhoc_btn_italic.pack(side="left", padx=2)
        self.adhoc_btn_underline = ctk.CTkButton(
            toolbar, text="U", width=30, font=ctk.CTkFont(underline=True), command=self._on_adhoc_underline_click
        )
        self.adhoc_btn_underline.pack(side="left", padx=2)
        self.adhoc_btn_highlight = ctk.CTkButton(
            toolbar, text="🖍 Highlight", width=90, command=self._on_adhoc_highlight_click
        )
        self.adhoc_btn_highlight.pack(side="left", padx=2)
        self.adhoc_btn_link = ctk.CTkButton(toolbar, text="🔗 Link", width=60, command=self._on_adhoc_insert_link)
        self.adhoc_btn_link.pack(side="left", padx=2)

        ctk.CTkLabel(c, text="Message", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=20, pady=(5, 2))
        self.adhoc_body_text = ctk.CTkTextbox(c, height=200, wrap="word")
        self.adhoc_body_text.pack(fill="x", padx=20, pady=(0, 10))
        rt.configure_base_tags(self.adhoc_body_text)

        # Inserts a mail-merge token (e.g. {{student_name}}) at the cursor.
        self.adhoc_body_merge_field_menu = create_merge_field_menu(toolbar, self.adhoc_body_text, include_resources=True)
        self.adhoc_body_merge_field_menu.pack(side="left", padx=(10, 2))

        # Note section - identical fields to a regular Action's note step
        # (AddActionView's note_subject/note_body/followup_note), so a
        # broadcast email can always be logged the same way any other
        # student contact is.
        ctk.CTkLabel(c, text="📝 Note Details (optional):", font=ctk.CTkFont(weight="bold")).pack(
            anchor="w", padx=20, pady=(10, 5)
        )

        # Insert Field on every note field, with course resources, so the
        # note can record which resources were sent (developer, 2026-12-20).
        ctk.CTkLabel(c, text="Enter Subject Line for Note:").pack(anchor="w", padx=20, pady=(0, 2))
        note_subject_row = ctk.CTkFrame(c, fg_color="transparent")
        note_subject_row.pack(anchor="w", padx=20, pady=(0, 5))
        self.adhoc_note_subject = ctk.CTkEntry(note_subject_row, placeholder_text="Note Subject", width=320)
        self.adhoc_note_subject.pack(side="left")
        self.adhoc_note_subject_merge_field_menu = create_merge_field_menu(
            note_subject_row, self.adhoc_note_subject, include_resources=True
        )
        self.adhoc_note_subject_merge_field_menu.pack(side="left", padx=(5, 0))

        note_body_label_row = ctk.CTkFrame(c, fg_color="transparent")
        note_body_label_row.pack(fill="x", padx=20, pady=(0, 2))
        ctk.CTkLabel(note_body_label_row, text="Enter Body of Note:").pack(side="left")
        self.adhoc_note_body = ctk.CTkTextbox(c, height=60)
        self.adhoc_note_body.pack(fill="x", padx=20, pady=(0, 5))
        self.adhoc_note_body_merge_field_menu = create_merge_field_menu(
            note_body_label_row, self.adhoc_note_body, include_resources=True
        )
        self.adhoc_note_body_merge_field_menu.pack(side="left", padx=(10, 0))

        ctk.CTkLabel(c, text="Enter Follow-up Note for Main Roster View:").pack(anchor="w", padx=20, pady=(0, 2))
        followup_row = ctk.CTkFrame(c, fg_color="transparent")
        followup_row.pack(anchor="w", padx=20, pady=(0, 10))
        self.adhoc_followup_note = ctk.CTkEntry(followup_row, placeholder_text="Follow-up Note", width=320)
        self.adhoc_followup_note.pack(side="left")
        self.adhoc_followup_merge_field_menu = create_merge_field_menu(
            followup_row, self.adhoc_followup_note, include_resources=True
        )
        self.adhoc_followup_merge_field_menu.pack(side="left", padx=(5, 0))

        self.btn_send_all = ctk.CTkButton(
            c, text="📤 Send Email to All Students", height=40,
            font=ctk.CTkFont(weight="bold"), command=self._on_send_all_clicked,
        )
        self.btn_send_all.pack(anchor="w", padx=20, pady=(0, 20))

    def _build_ad_hoc_filters(self, c) -> None:
        """Right under the heading, above Subject (developer, 2026-12-20): the
        Action screen's filter rows, to reach one class, or one class and a
        task/OA status. Starts with only the Add button; no filters = the
        whole roster. Cleared after each use, sent or cancelled."""
        self.adhoc_filter_rows = []
        filters_frame = ctk.CTkFrame(c, fg_color="transparent")
        filters_frame.pack(fill="x", padx=20, pady=(0, 10))
        ctk.CTkButton(
            filters_frame, text="➕ Add Filter Rule", width=110, height=22,
            font=ctk.CTkFont(size=11), command=self._add_adhoc_filter_row,
        ).pack(anchor="w")
        self.adhoc_filters_container = ctk.CTkFrame(filters_frame, fg_color="transparent")

    def _add_adhoc_filter_row(self) -> FilterRow:
        if not self.adhoc_filter_rows:
            self.adhoc_filters_container.pack(fill="x", pady=(4, 0))  # empty, it would leave a gap
        row = FilterRow(
            master=self.adhoc_filters_container,
            get_live_values=self._adhoc_live_values,
            on_remove=self._adhoc_filter_row_removed,
        )
        row.pack(fill="x", pady=2)
        self.adhoc_filter_rows.append(row)
        return row

    def _adhoc_filter_row_removed(self, row) -> None:
        self.adhoc_filter_rows = [r for r in self.adhoc_filter_rows if r is not row]
        if not self.adhoc_filter_rows:
            self.adhoc_filters_container.pack_forget()

    def _adhoc_live_values(self, field_name):
        return live_field_values(
            field_name, getattr(self.controller, "groups", []),
            getattr(self.controller, "student_data_provider", None),
        )

    def adhoc_filters(self):
        """The filter rows that are filled in, as filter conditions."""
        return [cond for row in self.adhoc_filter_rows for cond in [row.to_condition()] if cond is not None]

    def clear_adhoc_filters(self) -> None:
        for row in list(self.adhoc_filter_rows):
            row.destroy()
        self.adhoc_filter_rows = []
        self.adhoc_filters_container.pack_forget()

    # =========================================================================
    # WYSIWYG TOOLBAR (mirrors AdHocEmailModal / template editor)
    # =========================================================================
    def _get_adhoc_selection_range(self):
        try:
            return self.adhoc_body_text.index("sel.first"), self.adhoc_body_text.index("sel.last")
        except Exception:
            return None, None

    def _on_adhoc_bold_click(self) -> None:
        sel_first, sel_last = self._get_adhoc_selection_range()
        if sel_first and sel_last:
            rt.toggle_bold(self.adhoc_body_text, sel_first, sel_last)

    def _on_adhoc_italic_click(self) -> None:
        sel_first, sel_last = self._get_adhoc_selection_range()
        if sel_first and sel_last:
            rt.toggle_italic(self.adhoc_body_text, sel_first, sel_last)

    def _on_adhoc_underline_click(self) -> None:
        sel_first, sel_last = self._get_adhoc_selection_range()
        if sel_first and sel_last:
            rt.toggle_underline(self.adhoc_body_text, sel_first, sel_last)

    def _on_adhoc_highlight_click(self) -> None:
        sel_first, sel_last = self._get_adhoc_selection_range()
        if sel_first and sel_last:
            rt.toggle_highlight(self.adhoc_body_text, sel_first, sel_last)

    def _on_adhoc_insert_link(self) -> None:
        sel_first, sel_last = self._get_adhoc_selection_range()
        default_text = self.adhoc_body_text.get(sel_first, sel_last) if sel_first and sel_last else ""

        dialog = ctk.CTkInputDialog(text="Enter the URL for this link:", title="Insert Link")
        url = dialog.get_input()
        if not url:
            return

        if sel_first and sel_last:
            self.adhoc_body_text.delete(sel_first, sel_last)

        link_text = default_text if default_text else url
        start = self.adhoc_body_text.index("insert")
        self.adhoc_body_text.insert("insert", link_text)
        end = self.adhoc_body_text.index("insert")
        rt.add_link(self.adhoc_body_text, start, end, url, self._link_urls)

    # =========================================================================
    # BUTTON HANDLERS
    # =========================================================================
    def _on_send_welcome_clicked(self) -> None:
        if self.controller and hasattr(self.controller, "handle_send_welcome_emails"):
            self.controller.handle_send_welcome_emails()

    def _on_send_task_emails_clicked(self) -> None:
        if self.controller and hasattr(self.controller, "handle_send_task_emails"):
            self.controller.handle_send_task_emails(self.task_days_entry.get())

    def _on_send_oa_emails_clicked(self) -> None:
        if self.controller and hasattr(self.controller, "handle_send_oa_emails"):
            self.controller.handle_send_oa_emails()

    def _on_send_all_clicked(self) -> None:
        subject = self.adhoc_subject.get().strip()
        if not subject:
            messagebox.showwarning("Validation Error", "Subject cannot be empty.")
            return

        body = rt.extract_html(self.adhoc_body_text, self._link_urls)
        if not body.strip():
            messagebox.showwarning("Validation Error", "Message body cannot be empty.")
            return

        filters = self.adhoc_filters()
        # Wording from the developer, 2026-12-20.
        who = (
            "EVERY student meeting filters selected: " + ", ".join(describe_condition(f) for f in filters)
            if filters else "EVERY student on the roster"
        )
        confirm = messagebox.askokcancel(
            "Send to All Students?",
            f"❗ This will send this email to {who}.\n\n"
            f"Subject: {subject}\n\nAre you sure?"
        )
        # Filters clear after each use, sent or cancelled (developer, 2026-12-20).
        self.clear_adhoc_filters()
        if not confirm:
            return

        if self.controller and hasattr(self.controller, "handle_send_ad_hoc_email"):
            self.controller.handle_send_ad_hoc_email(
                filters=filters,
                subject=subject,
                body=body,
                signature=self.adhoc_signature_dropdown.get(),
                note_subject=self.adhoc_note_subject.get(),
                note_body=self.adhoc_note_body.get("0.0", "end-1c"),
                follow_up_note=self.adhoc_followup_note.get(),
            )

    def _on_run_batch_clicked(self) -> None:
        if self.controller and hasattr(self.controller, "handle_open_batch_runner"):
            # A batch's Task Emails step uses the same Days to look back box.
            self.controller.handle_open_batch_runner(self.task_days_entry.get())
