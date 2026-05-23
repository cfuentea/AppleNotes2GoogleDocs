import re
from html.parser import HTMLParser

class AppleNotesHTMLParser(HTMLParser):
    def __init__(self, attachments=None, safe_note_id="", attachment_path_map=None):
        super().__init__()
        self.attachments = attachments or []
        self.safe_note_id = safe_note_id
        self.attachment_path_map = attachment_path_map or {}
        self.markdown = []
        self.current_link = None
        self.link_text = []
        self.in_list = False
        self.list_type = None  # 'ul' or 'ol'
        
        # Format states
        self.bold_active = False
        self.italic_active = False
        
        # Track which attachments are processed inline in the body
        self.processed_attachment_ids = set()
        
        # Avoid double newlines
        self.last_char_is_newline = True

    def add_text(self, text):
        if text:
            # Escape standard markdown characters if they are inside text
            # (But keep standard text format clean)
            self.markdown.append(text)
            self.last_char_is_newline = text.endswith('\n')

    def add_newline(self):
        if not self.last_char_is_newline:
            self.markdown.append('\n')
            self.last_char_is_newline = True

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        
        if tag in ['b', 'strong']:
            self.markdown.append('**')
            self.bold_active = True
            self.last_char_is_newline = False
        elif tag in ['i', 'em']:
            self.markdown.append('*')
            self.italic_active = True
            self.last_char_is_newline = False
        elif tag == 'a':
            self.current_link = attrs_dict.get('href', '')
            self.link_text = []
        elif tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            self.add_newline()
            level = int(tag[1])
            self.markdown.append('#' * level + ' ')
            self.last_char_is_newline = False
        elif tag == 'ul':
            self.in_list = True
            self.list_type = 'ul'
            self.add_newline()
        elif tag == 'ol':
            self.in_list = True
            self.list_type = 'ol'
            self.add_newline()
        elif tag == 'li':
            # Add bullet points
            self.markdown.append('- ')
            self.last_char_is_newline = False
        elif tag == 'div':
            self.add_newline()
        elif tag == 'br':
            self.add_newline()
        elif tag == 'object':
            # This is where Apple Notes stores attachments!
            att_id = attrs_dict.get('data-attachment-id')
            if att_id:
                self.resolve_attachment_link(att_id)

    def handle_endtag(self, tag):
        if tag in ['b', 'strong']:
            self.markdown.append('**')
            self.bold_active = False
            self.last_char_is_newline = False
        elif tag in ['i', 'em']:
            self.markdown.append('*')
            self.italic_active = False
            self.last_char_is_newline = False
        elif tag == 'a':
            if self.current_link:
                link_title = ''.join(self.link_text).strip() or self.current_link
                # Append formatted markdown link
                self.markdown.append(f"[{link_title}]({self.current_link})")
                self.current_link = None
                self.link_text = []
                self.last_char_is_newline = False
        elif tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            self.add_newline()
        elif tag in ['ul', 'ol']:
            self.in_list = False
            self.list_type = None
            self.add_newline()
        elif tag == 'li':
            self.add_newline()
        elif tag == 'div':
            self.add_newline()

    def handle_data(self, data):
        # Clean JXA carriage return indicators
        data = data.replace('\r', '\n')
        
        if self.current_link is not None:
            self.link_text.append(data)
        else:
            self.add_text(data)

    def resolve_attachment_link(self, att_id):
        """
        Matches a data-attachment-id from JXA HTML against our extracted
        note attachments, producing a clean native inline Markdown reference.
        """
        matched_att = None
        # Check if the data-attachment-id matches the end of the JXA attachment ID
        # e.g., 'p4810' matches 'x-coredata://.../p4810'
        for att in self.attachments:
            full_id = att.get("id", "")
            if full_id.endswith(att_id) or att_id in full_id or att.get("content_id") == att_id:
                matched_att = att
                break
                
        if matched_att:
            filename = matched_att["name"]
            # Add to processed inline attachments
            self.processed_attachment_ids.add(matched_att["id"])
            # Look up dynamic path mapped by the caller
            relative_path = self.attachment_path_map.get(matched_att["id"]) or self.attachment_path_map.get(att_id)
            if not relative_path:
                relative_path = f"../attachments/{self.safe_note_id}/{filename}"
            
            # Determine if image based on extension
            ext = filename.lower().split('.')[-1] if '.' in filename else ''
            self.add_newline()
            if ext in ['png', 'jpg', 'jpeg', 'gif', 'svg', 'webp', 'bmp']:
                self.markdown.append(f"![{filename}]({relative_path})")
            else:
                self.markdown.append(f"[📎 Documento: {filename}]({relative_path})")
            self.add_newline()
        else:
            # Fallback if attachment info is not found in cache
            self.add_newline()
            self.markdown.append(f"*[📎 Archivo Adjunto (No disponible localmente - ID: {att_id})]*")
            self.add_newline()

    def get_markdown(self):
        # Join lines, clean double newlines and trim whitespace
        raw_md = ''.join(self.markdown)
        
        # Clean redundant double newlines or leading/trailing spaces
        cleaned_md = re.sub(r'\n{3,}', '\n\n', raw_md)
        return cleaned_md.strip()


def convert_html_to_markdown(html_body, attachments=None, safe_note_id="", attachment_path_map=None):
    """
    Main utility to parse JXA Apple Notes HTML into clean formatted Markdown
    resolving any embedded image/PDF attachment references locally.
    """
    if not html_body:
        html_body = "<div></div>"
        
    parser = AppleNotesHTMLParser(attachments=attachments, safe_note_id=safe_note_id, attachment_path_map=attachment_path_map)
    try:
        parser.feed(html_body)
    except Exception as e:
        # Fallback to plain regex tag stripping if HTML is fatally malformed
        plain_text = re.sub('<[^<]+?>', '', html_body)
        return plain_text
        
    markdown_content = parser.get_markdown()
    
    # Append unreferenced/non-inline attachments to the bottom of the note
    unreferenced_atts = []
    attachments = attachments or []
    for att in attachments:
        if att["id"] not in parser.processed_attachment_ids:
            unreferenced_atts.append(att)
            
    if unreferenced_atts:
        markdown_content += "\n\n### 📎 Archivos Adjuntos\n"
        for att in unreferenced_atts:
            filename = att["name"]
            att_id = att["id"]
            relative_path = attachment_path_map.get(att_id) if attachment_path_map else None
            if not relative_path:
                relative_path = f"../attachments/{safe_note_id}/{filename}"
                
            ext = filename.lower().split('.')[-1] if '.' in filename else ''
            if ext in ['png', 'jpg', 'jpeg', 'gif', 'svg', 'webp', 'bmp']:
                markdown_content += f"- ![{filename}]({relative_path})\n"
            else:
                markdown_content += f"- [📎 Documento: {filename}]({relative_path})\n"
                
    return markdown_content.strip()
