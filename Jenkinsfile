pipeline {
    agent any
    options {
        disableConcurrentBuilds()
        timeout(time: 20, unit: 'MINUTES')
    }
    parameters {
        booleanParam(name: 'LIVE_SMOKE', defaultValue: false,
                     description: 'Collect facts and check MinIO and SSH in the running local lab')
    }
    stages {
        stage('Install and lint') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/python -m pip install -r control-plane/requirements-dev.txt
                    make lint PYTHON="$PWD/.venv/bin/python"
                '''
            }
        }
        stage('Test with PostgreSQL') {
            steps {
                sh '.venv/bin/python scripts/jenkins_ci.py test'
            }
        }
        stage('Docker build') {
            steps {
                sh 'docker build -t config-drift-control-plane:jenkins control-plane'
            }
        }
        stage('Live collection smoke') {
            when { expression { params.LIVE_SMOKE } }
            steps {
                sh '.venv/bin/python scripts/jenkins_ci.py smoke'
            }
        }
    }
}
