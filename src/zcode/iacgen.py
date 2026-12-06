"""Terraform main.tf and Ansible playbook generators (form -> live preview -> Copy / Save)."""
import os
import re
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit, QCheckBox,
                             QPushButton, QPlainTextEdit, QFileDialog, QApplication)
from .i18n import T


def _name(s):
    return re.sub(r"[^A-Za-z0-9_-]", "-", s.strip()) or "my-app"


def terraform_main(project="my-app", region="us-east-1", itype="t3.micro", ami="", key_name="",
                   ssh_cidr="0.0.0.0/0", new_vpc=True, http=True, s3=False):
    p = _name(project)
    L = ['terraform {', '  required_providers {', '    aws = {', '      source  = "hashicorp/aws"',
         '      version = "~> 5.0"', '    }', '  }', '}', '', 'provider "aws" {', f'  region = "{region}"', '}', '']
    if new_vpc:
        L += [f'resource "aws_vpc" "main" {{', '  cidr_block           = "10.0.0.0/16"',
              '  enable_dns_hostnames = true', f'  tags = {{ Name = "{p}-vpc" }}', '}', '',
              f'resource "aws_subnet" "public" {{', '  vpc_id                  = aws_vpc.main.id',
              '  cidr_block              = "10.0.1.0/24"', '  map_public_ip_on_launch = true',
              f'  tags = {{ Name = "{p}-public" }}', '}', '',
              'resource "aws_internet_gateway" "gw" {', '  vpc_id = aws_vpc.main.id', '}', '',
              'resource "aws_route_table" "public" {', '  vpc_id = aws_vpc.main.id', '  route {',
              '    cidr_block = "0.0.0.0/0"', '    gateway_id = aws_internet_gateway.gw.id', '  }', '}', '',
              'resource "aws_route_table_association" "public" {', '  subnet_id      = aws_subnet.public.id',
              '  route_table_id = aws_route_table.public.id', '}', '']
        vpc_ref = "aws_vpc.main.id"
    else:
        L += ['data "aws_vpc" "default" {', '  default = true', '}', '']
        vpc_ref = "data.aws_vpc.default.id"
    L += [f'resource "aws_security_group" "web" {{', f'  name   = "{p}-sg"', f'  vpc_id = {vpc_ref}', '',
          '  ingress {', '    description = "SSH"', '    from_port   = 22', '    to_port     = 22',
          '    protocol    = "tcp"', f'    cidr_blocks = ["{ssh_cidr}"]', '  }']
    if http:
        L += ['', '  ingress {', '    description = "HTTP"', '    from_port   = 80', '    to_port     = 80',
              '    protocol    = "tcp"', '    cidr_blocks = ["0.0.0.0/0"]', '  }']
    L += ['', '  egress {', '    from_port   = 0', '    to_port     = 0', '    protocol    = "-1"',
          '    cidr_blocks = ["0.0.0.0/0"]', '  }', '}', '']
    L += ['resource "aws_instance" "server" {', f'  ami           = "{ami or "ami-0123456789abcdef0"}"',
          f'  instance_type = "{itype}"']
    if new_vpc:
        L += ['  subnet_id     = aws_subnet.public.id']
    if key_name:
        L += [f'  key_name      = "{key_name}"']
    L += ['  vpc_security_group_ids = [aws_security_group.web.id]', f'  tags = {{ Name = "{p}" }}', '}', '']
    if s3:
        L += [f'resource "aws_s3_bucket" "assets" {{', f'  bucket = "{p}-assets"', '}', '',
              'resource "aws_s3_bucket_public_access_block" "assets" {', '  bucket                  = aws_s3_bucket.assets.id',
              '  block_public_acls       = true', '  block_public_policy     = true',
              '  ignore_public_acls      = true', '  restrict_public_buckets = true', '}', '']
    L += ['output "public_ip" {', '  value = aws_instance.server.public_ip', '}', '']
    return "\n".join(L)


def terraform_warning(ssh_cidr):
    c = ssh_cidr.strip()
    if c in ("0.0.0.0/0", "::/0"):
        return "Warning: SSH from %s is open to the world. | تحذير: الـ SSH مفتوح للعالم كله من %s." % (c, c)
    if not re.match(r"^\d{1,3}(\.\d{1,3}){3}/\d{1,2}$", c):
        return "Warning: this does not look like a CIDR (example 203.0.113.5/32). | تحذير: هذا لا يبدو CIDR (مثال 203.0.113.5/32)."
    return ""


def ansible_playbook(hosts="servers", user="deploy", become=True, update=True, tools=False, nginx=False,
                     docker=False, ufw=False, create_user=False):
    L = ["---", "- name: Server setup playbook", f"  hosts: {hosts}", f"  become: {'true' if become else 'false'}", "  tasks:"]
    def task(name, mod, args):
        L.append(f"    - name: {name}")
        L.append(f"      ansible.builtin.{mod}:")
        for a in args:
            L.append(f"        {a}")
    if update:
        task("Update apt cache and upgrade packages", "apt", ["update_cache: true", "upgrade: dist"])
    if tools:
        task("Install common tools", "apt", ["name: [git, curl, htop, vim]", "state: present"])
    if nginx:
        task("Install Nginx", "apt", ["name: nginx", "state: present"])
        task("Enable and start Nginx", "service", ["name: nginx", "state: started", "enabled: true"])
    if docker:
        task("Install Docker", "apt", ["name: docker.io", "state: present"])
        task("Enable and start Docker", "service", ["name: docker", "state: started", "enabled: true"])
    if ufw:
        task("Install ufw", "apt", ["name: ufw", "state: present"])
        task("Allow SSH", "command", ["cmd: ufw allow OpenSSH"])
        task("Allow HTTP", "command", ["cmd: ufw allow 80/tcp"])
        task("Enable firewall", "command", ["cmd: ufw --force enable"])
    if create_user and user:
        task(f"Create user {user}", "user", [f"name: {user}", "shell: /bin/bash", "groups: sudo", "append: true"])
    if len(L) == 5:
        L.append("    []")
    return "\n".join(L) + "\n"


ANSIBLE_RUN = "ansible-playbook -i inventory.ini playbook.yml"


class _GenBase(QWidget):
    FILE = "x"
    def _finish(self, lay, form_widgets):
        row = QHBoxLayout()
        self.gen_btn = QPushButton("Generate | توليد"); self.gen_btn.setObjectName("accent")
        self.copy_btn = QPushButton("Copy | نسخ")
        self.save_btn = QPushButton("Save %s | احفظ الملف" % self.FILE)
        for b in (self.gen_btn, self.copy_btn, self.save_btn):
            row.addWidget(b)
        row.addStretch(1); lay.addLayout(row)
        self.warn = QLabel(""); self.warn.setWordWrap(True); lay.addWidget(self.warn)
        self.out = QPlainTextEdit(); self.out.setReadOnly(True); lay.addWidget(self.out, 1)
        self.gen_btn.clicked.connect(self.refresh)
        self.copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(self.out.toPlainText()))
        self.save_btn.clicked.connect(self.save)
        for w in form_widgets:
            (w.toggled if isinstance(w, QCheckBox) else w.textChanged).connect(self.refresh)

    def save(self, path=None):
        path = path or QFileDialog.getSaveFileName(self, "Save", os.path.join(os.path.expanduser("~"), self.FILE))[0]
        if not path:
            return None
        if os.path.exists(path) and self._ask_overwrite and not self._ask_overwrite(path):
            return None
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.out.toPlainText())
        from .savefeedback import saved
        saved(self, path, status=self.warn)
        return path

    _ask_overwrite = None


class TerraformGen(_GenBase):
    FILE = "main.tf"
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        hint = QLabel("Fill the form, the main.tf updates live. Copy it or save it, then run init / plan / apply in the Terraform tab. | "
                      "املأ النموذج وسيُحدَّث الملف تلقائيًا. انسخه أو احفظه، ثم شغّل init و plan و apply من تبويب Terraform.")
        hint.setObjectName("hint"); hint.setWordWrap(True); lay.addWidget(hint)
        f = QFormLayout()
        self.project = QLineEdit("my-app"); self.region = QLineEdit("us-east-1")
        self.itype = QLineEdit("t3.micro"); self.ami = QLineEdit("ami-0123456789abcdef0")
        self.key = QLineEdit(); self.cidr = QLineEdit("0.0.0.0/0")
        for lab, w in (("Project name | اسم المشروع", self.project), ("Region | المنطقة", self.region),
                       ("Instance type | نوع الخادم", self.itype), ("AMI ID | رقم الصورة", self.ami),
                       ("SSH key pair name (optional) | اسم مفتاح SSH (اختياري)", self.key),
                       ("SSH allowed from (CIDR) | SSH مسموح من (CIDR)", self.cidr)):
            f.addRow(QLabel(lab), w)
        lay.addLayout(f)
        self.vpc = QCheckBox("Create new VPC + subnet | اعمل VPC وشبكة فرعية جديدة"); self.vpc.setChecked(True)
        self.http = QCheckBox("Open HTTP (port 80) | افتح HTTP (منفذ 80)"); self.http.setChecked(True)
        self.s3 = QCheckBox("Add S3 bucket | ضيف مخزن S3")
        for c in (self.vpc, self.http, self.s3):
            lay.addWidget(c)
        self._finish(lay, [self.project, self.region, self.itype, self.ami, self.key, self.cidr, self.vpc, self.http, self.s3])
        self.refresh()

    def refresh(self):
        self.out.setPlainText(terraform_main(self.project.text(), self.region.text().strip() or "us-east-1",
                                             self.itype.text().strip() or "t3.micro", self.ami.text().strip(),
                                             self.key.text().strip(), self.cidr.text().strip() or "0.0.0.0/0",
                                             self.vpc.isChecked(), self.http.isChecked(), self.s3.isChecked()))
        from .i18n import set_textT, T
        w = terraform_warning(self.cidr.text())
        if w:
            set_textT(self.warn, w)
        else:
            self.warn.setText("")


class AnsibleGen(_GenBase):
    FILE = "playbook.yml"
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        hint = QLabel("Tick what the servers need, the playbook updates live. Save it, then run the command shown below. | "
                      "حدّد ما تحتاجه الخوادم وسيُحدَّث playbook تلقائيًا. احفظه وشغّل الأمر أدناه.")
        hint.setObjectName("hint"); hint.setWordWrap(True); lay.addWidget(hint)
        f = QFormLayout()
        self.hosts = QLineEdit("servers"); self.user = QLineEdit("deploy")
        f.addRow(QLabel("Hosts / group | الأجهزة / المجموعة"), self.hosts)
        f.addRow(QLabel("User to create / SSH user | المستخدم / مستخدم SSH"), self.user)
        lay.addLayout(f)
        self.cb = {}
        for key, lab, on in (("become", "Run as root (become) | شغّل كـ root (become)", True),
                             ("update", "Update system | حدّث النظام", True),
                             ("tools", "Install common tools (git, curl, htop, vim) | ثبّت أدوات شائعة (git, curl, htop, vim)", False),
                             ("nginx", "Install Nginx | ثبّت Nginx", False),
                             ("docker", "Install Docker | ثبّت Docker", False),
                             ("ufw", "Firewall (ufw: SSH + HTTP) | جدار ناري (ufw: SSH + HTTP)", False),
                             ("user", "Create a user | اعمل مستخدم", False)):
            c = QCheckBox(lab); c.setChecked(on); self.cb[key] = c; lay.addWidget(c)
        self._finish(lay, [self.hosts, self.user] + list(self.cb.values()))
        lay.addWidget(QLabel("Run command: | أمر التشغيل:"))
        self.cmd = QLineEdit(ANSIBLE_RUN); self.cmd.setReadOnly(True); lay.addWidget(self.cmd)
        self.refresh()

    def refresh(self):
        c = self.cb
        self.out.setPlainText(ansible_playbook(self.hosts.text().strip() or "all", self.user.text().strip(),
                                               c["become"].isChecked(), c["update"].isChecked(), c["tools"].isChecked(),
                                               c["nginx"].isChecked(), c["docker"].isChecked(), c["ufw"].isChecked(),
                                               c["user"].isChecked()))
