import pytest

from cv_bridge import person_name_from_yaml, resume_download_name


@pytest.mark.unit
def test_job_download_is_human_readable():
    name = resume_download_name(
        person='Aaron Guo',
        company='Fluidstack',
        title='Software Engineer, SCADA',
        mode='job',
    )
    assert name == 'Aaron Guo - Fluidstack - Software Engineer, SCADA.pdf'
    assert 'ashby_' not in name
    assert '_' not in name


@pytest.mark.unit
def test_master_and_playground_names():
    assert resume_download_name(person='Aaron Guo', mode='master') == 'Aaron Guo Master CV.pdf'
    assert resume_download_name(person='Aaron Guo', mode='playground') == 'Aaron Guo Playground.pdf'


@pytest.mark.unit
def test_strips_unsafe_and_emoji():
    name = resume_download_name(
        person='Aaron Guo',
        company='Fluidstack',
        title='Software Engineer ✅ / SCADA',
        mode='job',
    )
    assert '/' not in name
    assert '✅' not in name
    assert name.endswith('.pdf')


@pytest.mark.unit
def test_person_name_from_yaml():
    yaml_text = 'cv:\n  name: Aaron Guo\n  email: a@b.c\n'
    assert person_name_from_yaml(yaml_text) == 'Aaron Guo'
