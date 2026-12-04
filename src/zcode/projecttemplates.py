"""Stage E templates. Plain text written directly: no network, no installs, no generator is run.
Substitution is a plain replace of {name} and {modname} (so YAML/Helm/GitHub '${{ }}' braces stay untouched)."""

README = "# {name}\n\n%s\n"


def _t(id_, label, desc, main, files, readme):
    f = {"README.md": README % readme}
    f.update(files)
    return {"id": id_, "label": label, "desc": desc, "main": main, "files": f, "raw": True}


TEMPLATES = [
    _t("django", "Django app | تطبيق Django",
       "manage.py + project + one app, hand-written skeleton (pip install django first) | هيكل مكتوب يدويًا (ثبّت django أولًا)",
       "manage.py", {
        "requirements.txt": "Django>=4.2\n",
        "manage.py": '#!/usr/bin/env python3\nimport os\nimport sys\n\n\ndef main():\n    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "{modname}.settings")\n    from django.core.management import execute_from_command_line\n    execute_from_command_line(sys.argv)\n\n\nif __name__ == "__main__":\n    main()\n',
        "{modname}/__init__.py": "",
        "{modname}/settings.py": 'from pathlib import Path\n\nBASE_DIR = Path(__file__).resolve().parent.parent\nSECRET_KEY = "change-me-before-deploying"\nDEBUG = True\nALLOWED_HOSTS = []\nINSTALLED_APPS = [\n    "django.contrib.contenttypes",\n    "django.contrib.staticfiles",\n    "core",\n]\nMIDDLEWARE = ["django.middleware.common.CommonMiddleware"]\nROOT_URLCONF = "{modname}.urls"\nTEMPLATES = [{\n    "BACKEND": "django.template.backends.django.DjangoTemplates",\n    "DIRS": [],\n    "APP_DIRS": True,\n    "OPTIONS": {"context_processors": []},\n}]\nDATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}\nSTATIC_URL = "static/"\nDEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"\nUSE_TZ = True\n',
        "{modname}/urls.py": 'from django.urls import path\n\nfrom core import views\n\nurlpatterns = [path("", views.home)]\n',
        "{modname}/wsgi.py": 'import os\n\nfrom django.core.wsgi import get_wsgi_application\n\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "{modname}.settings")\napplication = get_wsgi_application()\n',
        "core/__init__.py": "",
        "core/apps.py": 'from django.apps import AppConfig\n\n\nclass CoreConfig(AppConfig):\n    name = "core"\n',
        "core/views.py": 'from django.http import HttpResponse\n\n\ndef home(request):\n    return HttpResponse("hello from {name}")\n',
        "core/models.py": "from django.db import models  # noqa: F401\n",
        ".gitignore": "__pycache__/\n*.pyc\n.venv/\ndb.sqlite3\n",
    }, "Django project.\n\nRun: `pip install -r requirements.txt && python3 manage.py runserver`"),

    _t("nestjs", "NestJS app | تطبيق NestJS",
       "TypeScript API, hand-written skeleton (npm install first) | واجهة TypeScript بهيكل يدوي (npm install أولًا)",
       "src/main.ts", {
        "package.json": '{\n  "name": "{name}",\n  "version": "0.1.0",\n  "private": true,\n  "scripts": {\n    "build": "tsc -p tsconfig.json",\n    "start": "node dist/main.js",\n    "start:dev": "ts-node src/main.ts"\n  },\n  "dependencies": {\n    "@nestjs/common": "^10.0.0",\n    "@nestjs/core": "^10.0.0",\n    "@nestjs/platform-express": "^10.0.0",\n    "reflect-metadata": "^0.2.0",\n    "rxjs": "^7.8.0"\n  },\n  "devDependencies": {\n    "@types/node": "^20.0.0",\n    "ts-node": "^10.9.0",\n    "typescript": "^5.4.0"\n  }\n}\n',
        "tsconfig.json": '{\n  "compilerOptions": {\n    "module": "commonjs",\n    "target": "ES2021",\n    "outDir": "dist",\n    "rootDir": "src",\n    "strict": true,\n    "esModuleInterop": true,\n    "experimentalDecorators": true,\n    "emitDecoratorMetadata": true,\n    "skipLibCheck": true\n  },\n  "include": ["src"]\n}\n',
        "src/main.ts": 'import "reflect-metadata";\nimport { NestFactory } from "@nestjs/core";\nimport { AppModule } from "./app.module";\n\nasync function bootstrap() {\n  const app = await NestFactory.create(AppModule);\n  await app.listen(3000);\n  console.log("{name} listening on http://localhost:3000");\n}\nbootstrap();\n',
        "src/app.module.ts": 'import { Module } from "@nestjs/common";\nimport { AppController } from "./app.controller";\n\n@Module({ controllers: [AppController] })\nexport class AppModule {}\n',
        "src/app.controller.ts": 'import { Controller, Get } from "@nestjs/common";\n\n@Controller()\nexport class AppController {\n  @Get()\n  hello(): string {\n    return "hello from {name}";\n  }\n}\n',
        ".gitignore": "node_modules/\ndist/\n",
    }, "NestJS API.\n\nRun: `npm install && npm run start:dev`"),

    _t("react", "React app (Vite) | تطبيق React (Vite)",
       "index.html + src/main.jsx, hand-written (npm install first) | بهيكل يدوي (npm install أولًا)",
       "src/App.jsx", {
        "package.json": '{\n  "name": "{name}",\n  "private": true,\n  "version": "0.1.0",\n  "type": "module",\n  "scripts": {\n    "dev": "vite",\n    "build": "vite build",\n    "preview": "vite preview"\n  },\n  "dependencies": {\n    "react": "^18.3.0",\n    "react-dom": "^18.3.0"\n  },\n  "devDependencies": {\n    "@vitejs/plugin-react": "^4.3.0",\n    "vite": "^5.4.0"\n  }\n}\n',
        "vite.config.js": 'import { defineConfig } from "vite";\nimport react from "@vitejs/plugin-react";\n\nexport default defineConfig({ plugins: [react()] });\n',
        "index.html": '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="UTF-8" />\n<meta name="viewport" content="width=device-width, initial-scale=1.0" />\n<title>{name}</title>\n</head>\n<body>\n<div id="root"></div>\n<script type="module" src="/src/main.jsx"></script>\n</body>\n</html>\n',
        "src/main.jsx": 'import React from "react";\nimport { createRoot } from "react-dom/client";\nimport App from "./App.jsx";\n\ncreateRoot(document.getElementById("root")).render(<App />);\n',
        "src/App.jsx": 'import { useState } from "react";\n\nexport default function App() {\n  const [n, setN] = useState(0);\n  return (\n    <main>\n      <h1>{name}</h1>\n      <button onClick={() => setN(n + 1)}>clicked {n} times</button>\n    </main>\n  );\n}\n',
        ".gitignore": "node_modules/\ndist/\n",
    }, "React app on Vite.\n\nRun: `npm install && npm run dev`"),

    _t("vue", "Vue app (Vite) | تطبيق Vue (Vite)",
       "index.html + src/App.vue, hand-written (npm install first) | بهيكل يدوي (npm install أولًا)",
       "src/App.vue", {
        "package.json": '{\n  "name": "{name}",\n  "private": true,\n  "version": "0.1.0",\n  "type": "module",\n  "scripts": {\n    "dev": "vite",\n    "build": "vite build",\n    "preview": "vite preview"\n  },\n  "dependencies": {\n    "vue": "^3.4.0"\n  },\n  "devDependencies": {\n    "@vitejs/plugin-vue": "^5.1.0",\n    "vite": "^5.4.0"\n  }\n}\n',
        "vite.config.js": 'import { defineConfig } from "vite";\nimport vue from "@vitejs/plugin-vue";\n\nexport default defineConfig({ plugins: [vue()] });\n',
        "index.html": '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="UTF-8" />\n<title>{name}</title>\n</head>\n<body>\n<div id="app"></div>\n<script type="module" src="/src/main.js"></script>\n</body>\n</html>\n',
        "src/main.js": 'import { createApp } from "vue";\nimport App from "./App.vue";\n\ncreateApp(App).mount("#app");\n',
        "src/App.vue": '<script setup>\nimport { ref } from "vue";\n\nconst n = ref(0);\n</script>\n\n<template>\n  <main>\n    <h1>{name}</h1>\n    <button @click="n++">clicked {{ n }} times</button>\n  </main>\n</template>\n',
        ".gitignore": "node_modules/\ndist/\n",
    }, "Vue 3 app on Vite.\n\nRun: `npm install && npm run dev`"),

    _t("java-maven", "Java (Maven) | جافا (Maven)",
       "pom.xml + App + JUnit test | مشروع Maven باختبار JUnit",
       "src/main/java/app/App.java", {
        "pom.xml": '<?xml version="1.0" encoding="UTF-8"?>\n<project xmlns="http://maven.apache.org/POM/4.0.0" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 http://maven.apache.org/xsd/maven-4.0.0.xsd">\n  <modelVersion>4.0.0</modelVersion>\n  <groupId>app</groupId>\n  <artifactId>{name}</artifactId>\n  <version>0.1.0</version>\n  <packaging>jar</packaging>\n  <properties>\n    <maven.compiler.release>11</maven.compiler.release>\n    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>\n  </properties>\n  <dependencies>\n    <dependency>\n      <groupId>org.junit.jupiter</groupId>\n      <artifactId>junit-jupiter</artifactId>\n      <version>5.10.2</version>\n      <scope>test</scope>\n    </dependency>\n  </dependencies>\n  <build>\n    <plugins>\n      <plugin>\n        <groupId>org.apache.maven.plugins</groupId>\n        <artifactId>maven-surefire-plugin</artifactId>\n        <version>3.2.5</version>\n      </plugin>\n    </plugins>\n  </build>\n</project>\n',
        "src/main/java/app/App.java": 'package app;\n\npublic class App {\n    public static String greeting() {\n        return "hello from {name}";\n    }\n\n    public static void main(String[] args) {\n        System.out.println(greeting());\n    }\n}\n',
        "src/test/java/app/AppTest.java": 'package app;\n\nimport static org.junit.jupiter.api.Assertions.assertTrue;\n\nimport org.junit.jupiter.api.Test;\n\nclass AppTest {\n    @Test\n    void greets() {\n        assertTrue(App.greeting().startsWith("hello"));\n    }\n}\n',
        ".gitignore": "target/\n",
    }, "Java project (Java 11+).\n\nTest: `mvn test`   Build: `mvn package`"),

    _t("laravel", "PHP / Laravel | PHP / Laravel",
       "composer.json + routes + controller skeleton (composer install first, no artisan generated) | هيكل بدون artisan (composer install أولًا)",
       "routes/web.php", {
        "composer.json": '{\n    "name": "app/{name}",\n    "type": "project",\n    "require": {\n        "php": "^8.2",\n        "laravel/framework": "^11.0"\n    },\n    "autoload": {\n        "psr-4": {\n            "App\\\\": "app/"\n        }\n    },\n    "minimum-stability": "stable",\n    "prefer-stable": true\n}\n',
        ".env.example": "APP_NAME={name}\nAPP_ENV=local\nAPP_KEY=\nAPP_DEBUG=true\nAPP_URL=http://localhost:8000\n",
        "routes/web.php": '<?php\n\nuse App\\Http\\Controllers\\HomeController;\nuse Illuminate\\Support\\Facades\\Route;\n\nRoute::get(\'/\', [HomeController::class, \'index\']);\n',
        "app/Http/Controllers/HomeController.php": '<?php\n\nnamespace App\\Http\\Controllers;\n\nclass HomeController\n{\n    public function index()\n    {\n        return view(\'welcome\', [\'name\' => \'{name}\']);\n    }\n}\n',
        "resources/views/welcome.blade.php": '<!doctype html>\n<html>\n<head><title>{{ $name }}</title></head>\n<body>\n<h1>hello from {{ $name }}</h1>\n</body>\n</html>\n',
        ".gitignore": "vendor/\n.env\nnode_modules/\n",
    }, "Laravel skeleton: composer.json, a route, a controller and a Blade view.\nIt is not the output of `laravel new`: run `composer install`, then add the framework bootstrap files (artisan, bootstrap/, public/index.php) with `composer create-project laravel/laravel` if you need the full tree."),

    _t("odoo-module", "Odoo module | موديول Odoo",
       "__manifest__.py + model + view + security | موديول بنموذج وواجهة وصلاحيات",
       "__manifest__.py", {
        "__manifest__.py": '{\n    "name": "{name}",\n    "version": "17.0.1.0.0",\n    "summary": "{name} module",\n    "depends": ["base"],\n    "data": [\n        "security/ir.model.access.csv",\n        "views/{modname}_views.xml",\n    ],\n    "license": "LGPL-3",\n    "installable": True,\n    "application": True,\n}\n',
        "__init__.py": "from . import models\n",
        "models/__init__.py": "from . import {modname}\n",
        "models/{modname}.py": 'from odoo import fields, models\n\n\nclass {modname}Record(models.Model):\n    _name = "{modname}.record"\n    _description = "{name} record"\n\n    name = fields.Char(required=True)\n    note = fields.Text()\n',
        "security/ir.model.access.csv": "id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\naccess_{modname}_record,{modname}.record,model_{modname}_record,base.group_user,1,1,1,1\n",
        "views/{modname}_views.xml": '<?xml version="1.0" encoding="utf-8"?>\n<odoo>\n    <record id="{modname}_record_list" model="ir.ui.view">\n        <field name="name">{modname}.record.list</field>\n        <field name="model">{modname}.record</field>\n        <field name="arch" type="xml">\n            <tree><field name="name"/></tree>\n        </field>\n    </record>\n    <record id="{modname}_record_action" model="ir.actions.act_window">\n        <field name="name">{name}</field>\n        <field name="res_model">{modname}.record</field>\n        <field name="view_mode">tree,form</field>\n    </record>\n    <menuitem id="{modname}_menu" name="{name}" action="{modname}_record_action"/>\n</odoo>\n',
        ".gitignore": "__pycache__/\n*.pyc\n",
    }, "Odoo 17 module skeleton. Put this folder in your addons path and install it from Apps."),

    _t("docker-compose", "Docker + Compose | Docker و Compose",
       "Dockerfile + compose.yaml + app | حاوية مع ملف compose",
       "compose.yaml", {
        "Dockerfile": 'FROM python:3.12-slim\nWORKDIR /app\nCOPY app.py .\nEXPOSE 8000\nCMD ["python3", "app.py"]\n',
        "compose.yaml": "services:\n  web:\n    build: .\n    ports:\n      - \"8000:8000\"\n    restart: unless-stopped\n",
        "app.py": 'from http.server import BaseHTTPRequestHandler, HTTPServer\n\n\nclass H(BaseHTTPRequestHandler):\n    def do_GET(self):\n        self.send_response(200)\n        self.end_headers()\n        self.wfile.write(b"hello from {name}\\n")\n\n\nHTTPServer(("0.0.0.0", 8000), H).serve_forever()\n',
        ".dockerignore": ".git\n",
    }, "Run: `docker compose up --build` then open http://localhost:8000"),

    _t("kubernetes", "Kubernetes manifests | ملفات Kubernetes",
       "namespace + deployment + service + configmap | ملفات جاهزة للتطبيق",
       "k8s/deployment.yaml", {
        "k8s/namespace.yaml": "apiVersion: v1\nkind: Namespace\nmetadata:\n  name: {name}\n",
        "k8s/configmap.yaml": "apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: {name}-config\n  namespace: {name}\ndata:\n  GREETING: \"hello from {name}\"\n",
        "k8s/deployment.yaml": "apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: {name}\n  namespace: {name}\nspec:\n  replicas: 2\n  selector:\n    matchLabels:\n      app: {name}\n  template:\n    metadata:\n      labels:\n        app: {name}\n    spec:\n      containers:\n        - name: {name}\n          image: nginx:1.27\n          ports:\n            - containerPort: 80\n          envFrom:\n            - configMapRef:\n                name: {name}-config\n          resources:\n            requests:\n              cpu: 50m\n              memory: 64Mi\n            limits:\n              cpu: 200m\n              memory: 128Mi\n",
        "k8s/service.yaml": "apiVersion: v1\nkind: Service\nmetadata:\n  name: {name}\n  namespace: {name}\nspec:\n  selector:\n    app: {name}\n  ports:\n    - port: 80\n      targetPort: 80\n",
    }, "Apply: `kubectl apply -f k8s/`  (replace the nginx image with yours)"),

    _t("helm", "Helm chart | Helm chart",
       "Chart.yaml + values + deployment/service templates | شارت جاهز",
       "Chart.yaml", {
        "Chart.yaml": "apiVersion: v2\nname: {name}\ndescription: A Helm chart for {name}\ntype: application\nversion: 0.1.0\nappVersion: \"1.0.0\"\n",
        "values.yaml": "replicaCount: 1\nimage:\n  repository: nginx\n  tag: \"1.27\"\nservice:\n  port: 80\n",
        ".helmignore": ".git\n",
        "templates/_helpers.tpl": "{{- define \"{name}.fullname\" -}}\n{{- .Release.Name | trunc 63 | trimSuffix \"-\" -}}\n{{- end -}}\n",
        "templates/deployment.yaml": "apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: {{ include \"{name}.fullname\" . }}\nspec:\n  replicas: {{ .Values.replicaCount }}\n  selector:\n    matchLabels:\n      app: {{ include \"{name}.fullname\" . }}\n  template:\n    metadata:\n      labels:\n        app: {{ include \"{name}.fullname\" . }}\n    spec:\n      containers:\n        - name: {{ .Chart.Name }}\n          image: \"{{ .Values.image.repository }}:{{ .Values.image.tag }}\"\n          ports:\n            - containerPort: 80\n",
        "templates/service.yaml": "apiVersion: v1\nkind: Service\nmetadata:\n  name: {{ include \"{name}.fullname\" . }}\nspec:\n  selector:\n    app: {{ include \"{name}.fullname\" . }}\n  ports:\n    - port: {{ .Values.service.port }}\n      targetPort: 80\n",
    }, "Check: `helm lint .`   Render: `helm template .`   Install: `helm install {name} .`"),

    _t("terraform", "Terraform | Terraform",
       "main.tf + variables + outputs (local provider, no cloud account) | يعمل محليًا بدون حساب سحابي",
       "main.tf", {
        "main.tf": 'terraform {\n  required_version = ">= 1.5"\n  required_providers {\n    local = {\n      source  = "hashicorp/local"\n      version = "~> 2.5"\n    }\n  }\n}\n\nresource "local_file" "greeting" {\n  filename = "${path.module}/${var.file_name}"\n  content  = "hello from {name}\\n"\n}\n',
        "variables.tf": 'variable "file_name" {\n  type        = string\n  description = "File the example resource writes"\n  default     = "greeting.txt"\n}\n',
        "outputs.tf": 'output "greeting_path" {\n  value = local_file.greeting.filename\n}\n',
        ".gitignore": ".terraform/\n*.tfstate\n*.tfstate.*\n",
    }, "Run: `terraform init && terraform plan`. Swap the local provider for your cloud provider when ready."),

    _t("ansible-playbook", "Ansible playbook | Ansible playbook",
       "inventory + playbook + ansible.cfg | playbook مع inventory",
       "site.yml", {
        "ansible.cfg": "[defaults]\ninventory = inventory.ini\nhost_key_checking = False\n",
        "inventory.ini": "[local]\nlocalhost ansible_connection=local\n",
        "site.yml": "---\n- name: {name} playbook\n  hosts: local\n  gather_facts: false\n  tasks:\n    - name: Write a greeting file\n      ansible.builtin.copy:\n        content: \"hello from {name}\\n\"\n        dest: /tmp/{name}-greeting.txt\n        mode: \"0644\"\n",
    }, "Check: `ansible-playbook site.yml --syntax-check`   Run: `ansible-playbook site.yml`"),

    _t("ansible-role", "Ansible role | Ansible role",
       "role tree: tasks, handlers, defaults, meta + playbook that uses it | شجرة role كاملة",
       "roles/{name}/tasks/main.yml", {
        "ansible.cfg": "[defaults]\ninventory = inventory.ini\nroles_path = roles\nhost_key_checking = False\n",
        "inventory.ini": "[local]\nlocalhost ansible_connection=local\n",
        "site.yml": "---\n- name: apply {name}\n  hosts: local\n  gather_facts: false\n  roles:\n    - {name}\n",
        "roles/{name}/tasks/main.yml": "---\n- name: Write a greeting file\n  ansible.builtin.copy:\n    content: \"{{ {modname}_greeting }}\\n\"\n    dest: \"{{ {modname}_path }}\"\n    mode: \"0644\"\n  notify: greeting written\n",
        "roles/{name}/handlers/main.yml": "---\n- name: greeting written\n  ansible.builtin.debug:\n    msg: \"greeting file updated\"\n",
        "roles/{name}/defaults/main.yml": "---\n{modname}_greeting: hello from {name}\n{modname}_path: /tmp/{name}-greeting.txt\n",
        "roles/{name}/meta/main.yml": "---\ngalaxy_info:\n  author: you\n  description: {name} role\n  license: MIT\n  min_ansible_version: \"2.14\"\n  platforms: []\ndependencies: []\n",
    }, "Check: `ansible-playbook site.yml --syntax-check`   Run: `ansible-playbook site.yml`"),

    _t("github-actions", "GitHub Actions | GitHub Actions",
       "CI workflow for a Python or Node repo | مسار CI جاهز",
       ".github/workflows/ci.yml", {
        ".github/workflows/ci.yml": "name: CI\n\non:\n  push:\n    branches: [main]\n  pull_request:\n\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - uses: actions/setup-python@v5\n        with:\n          python-version: \"3.12\"\n      - name: Install\n        run: pip install -r requirements.txt\n      - name: Test\n        run: python -m pytest\n      - name: Show ref\n        run: echo \"built ${{ github.sha }}\"\n",
        "requirements.txt": "pytest\n",
        "tests/test_smoke.py": "def test_ok():\n    assert 1 + 1 == 2\n",
    }, "Push to GitHub and the workflow runs on every push to main and every pull request."),

    _t("gitlab-ci", "GitLab CI | GitLab CI",
       ".gitlab-ci.yml with test and build stages | ملف .gitlab-ci.yml بمرحلتين",
       ".gitlab-ci.yml", {
        ".gitlab-ci.yml": "stages:\n  - test\n  - build\n\ntest:\n  stage: test\n  image: python:3.12-slim\n  script:\n    - pip install -r requirements.txt\n    - python -m pytest\n\nbuild:\n  stage: build\n  image: python:3.12-slim\n  script:\n    - echo \"building $CI_COMMIT_SHORT_SHA\"\n  rules:\n    - if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH\n",
        "requirements.txt": "pytest\n",
        "tests/test_smoke.py": "def test_ok():\n    assert 1 + 1 == 2\n",
    }, "Push to GitLab and the pipeline runs: test, then build on the default branch."),

    _t("cpp-cmake", "C++ with CMake | C++ مع CMake",
       "CMakeLists.txt + main.cpp + a small library and test | مشروع CMake بمكتبة واختبار",
       "src/main.cpp", {
        "CMakeLists.txt": "cmake_minimum_required(VERSION 3.16)\nproject({name} LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 17)\nset(CMAKE_CXX_STANDARD_REQUIRED ON)\n\nadd_library(greeter src/greeter.cpp)\ntarget_include_directories(greeter PUBLIC src)\n\nadd_executable({name} src/main.cpp)\ntarget_link_libraries({name} PRIVATE greeter)\n\nenable_testing()\nadd_executable(greeter_test tests/greeter_test.cpp)\ntarget_link_libraries(greeter_test PRIVATE greeter)\nadd_test(NAME greeter COMMAND greeter_test)\n",
        "src/greeter.h": "#pragma once\n#include <string>\n\nstd::string greeting(const std::string &who);\n",
        "src/greeter.cpp": "#include \"greeter.h\"\n\nstd::string greeting(const std::string &who) {\n    return \"hello from \" + who;\n}\n",
        "src/main.cpp": "#include <iostream>\n#include \"greeter.h\"\n\nint main() {\n    std::cout << greeting(\"{name}\") << std::endl;\n    return 0;\n}\n",
        "tests/greeter_test.cpp": "#include <cstdlib>\n#include \"greeter.h\"\n\nint main() {\n    return greeting(\"x\") == \"hello from x\" ? EXIT_SUCCESS : EXIT_FAILURE;\n}\n",
        ".gitignore": "build/\n",
    }, "Build: `cmake -B build && cmake --build build`   Test: `ctest --test-dir build`"),
]
