"""File generator templates - one-click starter files.

The first 21 entries are carried verbatim from Z Code 1.0.0 (DevOps Studio).
"""

GENERATORS = [
    {
        "name": 'Dockerfile (Python app)',
        "name_ar": 'Dockerfile (تطبيق Python)',
        "filename": 'Dockerfile',
        "body": 'FROM python:3.12-slim\n\nWORKDIR /app\n\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\n\nCOPY . .\n\nEXPOSE 8000\nCMD ["python", "app.py"]\n',
    },
    {
        "name": 'Dockerfile (multi-stage Go)',
        "name_ar": 'Dockerfile (مراحل متعددة، Go)',
        "filename": 'Dockerfile',
        "body": 'FROM golang:1.22-alpine AS build\nWORKDIR /src\nCOPY . .\nRUN go build -o /bin/app ./cmd/app\n\nFROM alpine:3.20\nCOPY --from=build /bin/app /bin/app\nEXPOSE 8080\nENTRYPOINT ["/bin/app"]\n',
    },
    {
        "name": 'docker-compose.yml (app + db)',
        "name_ar": 'docker-compose.yml (تطبيق وقاعدة بيانات)',
        "filename": 'docker-compose.yml',
        "body": '# ${DB_PASSWORD} is a placeholder, not a password: put DB_PASSWORD=... in a .env file\n# beside this one (docker compose reads it) or export it before `docker compose up`,\n# and never commit the real value.\nservices:\n  app:\n    build: .\n    ports:\n      - "8000:8000"\n    environment:\n      - DATABASE_URL=postgres://app:${DB_PASSWORD}@db:5432/app\n    depends_on:\n      - db\n    restart: unless-stopped\n\n  db:\n    image: postgres:16-alpine\n    environment:\n      - POSTGRES_USER=app\n      - POSTGRES_PASSWORD=${DB_PASSWORD}\n      - POSTGRES_DB=app\n    volumes:\n      - db-data:/var/lib/postgresql/data\n\nvolumes:\n  db-data:\n',
    },
    {
        "name": 'K8s Deployment',
        "name_ar": 'K8s: نشر',
        "filename": 'deployment.yaml',
        "body": 'apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: my-app\n  labels:\n    app: my-app\nspec:\n  replicas: 2\n  selector:\n    matchLabels:\n      app: my-app\n  template:\n    metadata:\n      labels:\n        app: my-app\n    spec:\n      containers:\n        - name: my-app\n          image: registry.example.com/my-app:1.0.0\n          ports:\n            - containerPort: 8000\n          resources:\n            requests:\n              cpu: 100m\n              memory: 128Mi\n            limits:\n              cpu: 500m\n              memory: 256Mi\n          readinessProbe:\n            httpGet:\n              path: /health\n              port: 8000\n            initialDelaySeconds: 5\n            periodSeconds: 10\n',
    },
    {
        "name": 'K8s Service',
        "name_ar": 'K8s: خدمة',
        "filename": 'service.yaml',
        "body": 'apiVersion: v1\nkind: Service\nmetadata:\n  name: my-app\nspec:\n  selector:\n    app: my-app\n  ports:\n    - port: 80\n      targetPort: 8000\n  type: ClusterIP\n',
    },
    {
        "name": 'K8s Ingress',
        "name_ar": 'K8s: مدخل',
        "filename": 'ingress.yaml',
        "body": 'apiVersion: networking.k8s.io/v1\nkind: Ingress\nmetadata:\n  name: my-app\n  annotations:\n    nginx.ingress.kubernetes.io/rewrite-target: /\nspec:\n  ingressClassName: nginx\n  rules:\n    - host: app.example.com\n      http:\n        paths:\n          - path: /\n            pathType: Prefix\n            backend:\n              service:\n                name: my-app\n                port:\n                  number: 80\n',
    },
    {
        "name": 'K8s ConfigMap',
        "name_ar": 'K8s: خريطة إعداد',
        "filename": 'configmap.yaml',
        "body": 'apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: my-app-config\ndata:\n  APP_ENV: production\n  LOG_LEVEL: info\n  app.conf: |\n    key=value\n',
    },
    {
        "name": 'nginx reverse proxy',
        "name_ar": 'nginx: وكيل عكسي',
        "filename": 'nginx.conf',
        "body": 'server {\n    listen 80;\n    server_name example.com;\n\n    location / {\n        proxy_pass http://127.0.0.1:8000;\n        proxy_set_header Host $host;\n        proxy_set_header X-Real-IP $remote_addr;\n        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;\n        proxy_set_header X-Forwarded-Proto $scheme;\n    }\n\n    client_max_body_size 25m;\n    access_log /var/log/nginx/app_access.log;\n    error_log /var/log/nginx/app_error.log;\n}\n',
    },
    {
        "name": 'GitHub Actions CI',
        "name_ar": 'GitHub Actions: تكامل مستمر',
        "filename": 'ci.yml',
        "body": 'name: CI\n\non:\n  push:\n    branches: [main]\n  pull_request:\n\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.12"\n      - run: pip install -r requirements.txt\n      - run: pytest -q\n\n  docker:\n    runs-on: ubuntu-latest\n    needs: test\n    steps:\n      - uses: actions/checkout@v4\n      - uses: docker/build-push-action@v6\n        with:\n          context: .\n          push: false\n          tags: my-app:latest\n',
    },
    {
        "name": 'GitLab CI',
        "name_ar": 'GitLab CI: تكامل مستمر',
        "filename": '.gitlab-ci.yml',
        "body": 'stages: [test, build, deploy]\n\ntest:\n  stage: test\n  image: python:3.12-slim\n  script:\n    - pip install -r requirements.txt\n    - pytest -q\n\nbuild:\n  stage: build\n  image: docker:27\n  services: [docker:27-dind]\n  script:\n    - docker build -t $CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA .\n    - docker push $CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA\n\ndeploy:\n  stage: deploy\n  script:\n    - echo "deploy here (ssh / ansible / kubectl)"\n  when: manual\n',
    },
    {
        "name": 'Jenkinsfile',
        "name_ar": 'Jenkinsfile: خط Jenkins',
        "filename": 'Jenkinsfile',
        "body": "pipeline {\n    agent any\n    stages {\n        stage('Test') {\n            steps { sh 'pytest -q' }\n        }\n        stage('Build') {\n            steps { sh 'docker build -t my-app:$BUILD_NUMBER .' }\n        }\n        stage('Deploy') {\n            when { branch 'main' }\n            steps { sh 'echo deploy step' }\n        }\n    }\n}\n",
    },
    {
        "name": 'Terraform (VPC + EC2)',
        "name_ar": 'Terraform (شبكة VPC وEC2)',
        "filename": 'main.tf',
        "body": 'terraform {\n  required_providers {\n    aws = {\n      source  = "hashicorp/aws"\n      version = "~> 5.0"\n    }\n  }\n}\n\nprovider "aws" {\n  region = var.region\n}\n\nvariable "region" {\n  default = "eu-west-1"\n}\n\nresource "aws_vpc" "main" {\n  cidr_block = "10.0.0.0/16"\n  tags = {\n    Name = "main"\n  }\n}\n\nresource "aws_subnet" "public" {\n  vpc_id                  = aws_vpc.main.id\n  cidr_block              = "10.0.1.0/24"\n  map_public_ip_on_launch = true\n}\n\noutput "vpc_id" {\n  value = aws_vpc.main.id\n}\n',
    },
    {
        "name": 'Ansible playbook',
        "name_ar": 'Ansible: دفتر مهام',
        "filename": 'playbook.yml',
        "body": '- name: Configure web servers\n  hosts: web\n  become: true\n  vars:\n    app_port: 8000\n  tasks:\n    - name: Install nginx\n      apt:\n        name: nginx\n        state: present\n        update_cache: true\n\n    - name: Copy config\n      template:\n        src: nginx.conf.j2\n        dest: /etc/nginx/sites-available/app\n      notify: Restart nginx\n\n    - name: Enable site\n      file:\n        src: /etc/nginx/sites-available/app\n        dest: /etc/nginx/sites-enabled/app\n        state: link\n\n  handlers:\n    - name: Restart nginx\n      service:\n        name: nginx\n        state: restarted\n',
    },
    {
        "name": 'systemd service',
        "name_ar": 'خدمة systemd',
        "filename": 'myapp.service',
        "body": '[Unit]\nDescription=My App\nAfter=network.target\n\n[Service]\nType=simple\nUser=app\nWorkingDirectory=/opt/myapp\nExecStart=/opt/myapp/start.sh\nRestart=on-failure\nRestartSec=5\nEnvironment=APP_ENV=production\n\n[Install]\nWantedBy=multi-user.target\n',
    },
    {
        "name": 'Bash script',
        "name_ar": 'سكربت Bash',
        "filename": 'script.sh',
        "body": '#!/usr/bin/env bash\nset -euo pipefail\n\nmain() {\n    echo "hello from bash"\n}\n\nmain "$@"\n',
    },
    {
        "name": 'Python script',
        "name_ar": 'سكربت Python',
        "filename": 'main.py',
        "body": '#!/usr/bin/env python3\n\n\ndef main():\n    print("hello from python")\n\n\nif __name__ == "__main__":\n    main()\n',
    },
    {
        "name": 'Rust main.rs',
        "name_ar": 'Rust: ملف main.rs',
        "filename": 'main.rs',
        "body": 'fn main() {\n    println!("hello from rust");\n}\n',
    },
    {
        "name": '.gitignore (DevOps)',
        "name_ar": '.gitignore (ديفوبس)',
        "filename": '.gitignore',
        "body": '__pycache__/\n*.pyc\n.venv/\nnode_modules/\ntarget/\n.env\n.env.*\n*.tfstate\n*.tfstate.*\n.terraform/\n.terraform.lock.hcl\n*.pem\n*.key\n.kube/\nconfig\n.DS_Store\n*.log\n',
    },
    {
        "name": '.dockerignore',
        "name_ar": '.dockerignore (استثناءات Docker)',
        "filename": '.dockerignore',
        "body": '.git\n.gitignore\nDockerfile\ndocker-compose.yml\n__pycache__/\n*.pyc\n.venv/\nnode_modules/\n*.md\n.env\n',
    },
    {
        "name": 'Makefile',
        "name_ar": 'Makefile (أوامر البناء)',
        "filename": 'Makefile',
        "body": '.PHONY: build test run deploy\n\nbuild:\n\tdocker build -t my-app:latest .\n\ntest:\n\tpytest -q\n\nrun:\n\tdocker compose up -d\n\ndeploy:\n\tkubectl apply -f k8s/\n',
    },
    {
        "name": 'README.md',
        "name_ar": 'README.md (ملف التعريف)',
        "filename": 'README.md',
        "body": '# Project\n\n## Install\n\n## Usage\n\n## Developed by Eng. Zeyad Hossam\n',
    },
    {
        "name": 'Full-stack compose',
        "name_ar": 'compose لتطبيق كامل',
        "filename": 'docker-compose.yml',
        "body": 'version: "3.9"\nservices:\n  app:\n    build: .\n    ports: ["8000:8000"]\n    environment:\n      - DATABASE_URL=postgres://app:${DB_PASSWORD}@db:5432/app\n    depends_on: [db]\n  db:\n    image: postgres:16\n    environment:\n      POSTGRES_USER: app\n      POSTGRES_PASSWORD: ${DB_PASSWORD}\n    volumes: [dbdata:/var/lib/postgresql/data]\n  nginx:\n    image: nginx:alpine\n    ports: ["80:80"]\n    depends_on: [app]\nvolumes:\n  dbdata:\n',
    },
    {
        "name": 'GitHub Actions (Docker deploy)',
        "name_ar": 'GitHub Actions (نشر Docker)',
        "filename": 'deploy.yml',
        "body": 'name: deploy\non:\n  push:\n    branches: [main]\njobs:\n  docker:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - uses: docker/setup-buildx-action@v3\n      - uses: docker/login-action@v3\n        with:\n          username: ${{ secrets.DOCKER_USER }}\n          password: ${{ secrets.DOCKER_TOKEN }}\n      - uses: docker/build-push-action@v5\n        with:\n          push: true\n          tags: user/app:latest\n',
    },
    {
        "name": 'K8s Namespace + limits',
        "name_ar": 'K8s: نطاق وحدود',
        "filename": 'namespace.yaml',
        "body": 'apiVersion: v1\nkind: Namespace\nmetadata:\n  name: myapp\n---\napiVersion: v1\nkind: ResourceQuota\nmetadata:\n  name: quota\n  namespace: myapp\nspec:\n  hard:\n    pods: "10"\n    requests.cpu: "4"\n    requests.memory: 8Gi\n',
    },
    {
        "name": 'Terraform (S3 bucket)',
        "name_ar": 'Terraform (دلو S3)',
        "filename": 's3.tf',
        "body": 'terraform {\n  required_providers {\n    aws = { source = "hashicorp/aws", version = "~> 5.0" }\n  }\n}\n\nprovider "aws" {\n  region = "eu-west-1"\n}\n\nresource "aws_s3_bucket" "assets" {\n  bucket = "my-assets-bucket"\n}\n\nresource "aws_s3_bucket_public_access_block" "assets" {\n  bucket                  = aws_s3_bucket.assets.id\n  block_public_acls       = true\n  block_public_policy     = true\n  ignore_public_acls      = true\n  restrict_public_buckets = true\n}\n',
    },
    {
        "name": 'Cron cheatsheet',
        "name_ar": 'ورقة مرجعية لـCron',
        "filename": 'crontab.txt',
        "body": '# m h dom mon dow  command\n# * * * * *        every minute\n# */5 * * * *      every 5 minutes\n# 0 * * * *        every hour\n# 0 9 * * *        every day at 09:00\n# 0 9 * * 1-5      weekdays at 09:00\n# 0 0 1 * *        first of the month\n# @reboot          at startup\n# @daily           once a day (00:00)\n',
    },
    {
        "name": 'HTML5 page',
        "name_ar": 'صفحة HTML5',
        "filename": 'index.html',
        "body": '<!DOCTYPE html>\n<html lang="en">\n<head>\n  <meta charset="UTF-8">\n  <meta name="viewport" content="width=device-width, initial-scale=1.0">\n  <title>My page</title>\n  <link rel="stylesheet" href="style.css">\n</head>\n<body>\n  <header><h1>Hello</h1></header>\n  <main>\n    <p>Edit me, then open the Web preview (View | عرض).</p>\n  </main>\n  <script src="app.js"></script>\n</body>\n</html>\n',
    },
    {
        "name": 'CSS starter',
        "name_ar": 'بداية CSS',
        "filename": 'style.css',
        "body": ':root {\n  --bg: #0e1626;\n  --fg: #e8edf5;\n  --accent: #d4af37;\n}\n\n* { box-sizing: border-box; }\n\nbody {\n  margin: 0;\n  font-family: system-ui, sans-serif;\n  background: var(--bg);\n  color: var(--fg);\n}\n\na { color: var(--accent); }\n',
    },
    {
        "name": 'JavaScript module',
        "name_ar": 'وحدة JavaScript',
        "filename": 'app.js',
        "body": '// app.js\nexport function init() {\n  console.log("ready");\n}\n\ndocument.addEventListener("DOMContentLoaded", init);\n',
    },

    {
        "name": 'C++ main',
        "name_ar": 'C++: ملف main',
        "filename": 'main.cpp',
        "body": '#include <iostream>\n#include <string>\n\nint main() {\n    std::cout << "Hello from Z Code" << std::endl;\n    return 0;\n}\n',
    },
    {
        "name": 'C# console (Program.cs)',
        "name_ar": 'C#: تطبيق طرفية (Program.cs)',
        "filename": 'Program.cs',
        "body": 'using System;\n\nclass Program\n{\n    static void Main(string[] args)\n    {\n        Console.WriteLine("Hello from Z Code");\n    }\n}\n',
    },
    {
        "name": 'Go main',
        "name_ar": 'Go: ملف main',
        "filename": 'main.go',
        "body": 'package main\n\nimport "fmt"\n\nfunc main() {\n    fmt.Println("Hello from Z Code")\n}\n',
    },
    {
        "name": 'Node.js app',
        "name_ar": 'تطبيق Node.js',
        "filename": 'app.js',
        "body": 'const http = require("http");\n\nconst server = http.createServer((req, res) => {\n  res.writeHead(200, { "Content-Type": "text/plain" });\n  res.end("Hello from Z Code\\n");\n});\n\nserver.listen(3000, () => console.log("http://localhost:3000"));\n',
    },
    {
        "name": 'package.json (web app)',
        "name_ar": 'package.json (تطبيق ويب)',
        "filename": 'package.json',
        "body": '{\n  "name": "my-app",\n  "version": "1.0.0",\n  "private": true,\n  "scripts": {\n    "start": "node app.js",\n    "dev": "node app.js"\n  }\n}\n',
    },
]
