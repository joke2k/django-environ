# This file is part of the django-environ.
#
# Copyright (c) 2024-present, Daniele Faraglia <daniele.faraglia@gmail.com>
# Copyright (c) 2021-2024, Serghei Iakovlev <oss@serghei.pl>
# Copyright (c) 2013-2021, Daniele Faraglia <daniele.faraglia@gmail.com>
#
# For the full copyright and license information, please view
# the LICENSE.txt file that was distributed with this source code.

from unittest import mock

import pytest
import django
from django.core.exceptions import ImproperlyConfigured

import environ.compat
from environ import Env
from environ.compat import (
    PYMEMCACHE_DRIVER,
    REDIS_DRIVER,
)


def test_base_options_parsing_memcache():
    url = ('memcache://127.0.0.1:11211/?timeout=0&'
           'key_prefix=cache_&key_function=foo.get_key&version=1')
    url = Env.cache_url_config(url)

    assert url['KEY_PREFIX'] == 'cache_'
    assert url['KEY_FUNCTION'] == 'foo.get_key'
    assert url['TIMEOUT'] == 0
    assert url['VERSION'] == 1


@pytest.mark.parametrize('redis_driver,timeout_key',
    [
        ('django.core.cache.backends.redis.RedisCache', 'timeout'),
        ('django_redis.cache.RedisCache', 'TIMEOUT'),
    ],
    ids=[
        'django',
        'django_redis',
    ],
)
def test_base_options_parsing_redis(redis_driver, timeout_key):
    mocked_cache_schemes = Env.CACHE_SCHEMES.copy()
    mocked_cache_schemes.update({
        'rediscache': redis_driver,
        'redis': redis_driver,
        'rediss': redis_driver,
    })
    with mock.patch.object(Env, 'CACHE_SCHEMES', mocked_cache_schemes):
        url = 'redis://127.0.0.1:6379/?timeout=None'
        url = Env.cache_url_config(url)

        assert url[timeout_key] is None


@pytest.mark.parametrize(
    'url,backend,location',
    [
        ('dbcache://my_cache_table',
         'django.core.cache.backends.db.DatabaseCache', 'my_cache_table'),
        ('filecache:///var/tmp/django_cache',
         'django.core.cache.backends.filebased.FileBasedCache',
         '/var/tmp/django_cache'),
        ('filecache://C:/foo/bar',
         'django.core.cache.backends.filebased.FileBasedCache', 'C:/foo/bar'),
        ('locmemcache://',
         'django.core.cache.backends.locmem.LocMemCache', ''),
        ('locmemcache://unique-snowflake',
         'django.core.cache.backends.locmem.LocMemCache', 'unique-snowflake'),
        ('dummycache://',
         'django.core.cache.backends.dummy.DummyCache', ''),
        ('rediss://127.0.0.1:6379/1', REDIS_DRIVER,
         'rediss://127.0.0.1:6379/1'),
        ('rediscache://:redispass@127.0.0.1:6379/0', REDIS_DRIVER,
         'redis://:redispass@127.0.0.1:6379/0'),
        ('rediscache://host1:6379,host2:6379,host3:9999/1', REDIS_DRIVER,
         ['redis://host1:6379/1', 'redis://host2:6379/1',
          'redis://host3:9999/1']),
        ('rediscache:///path/to/socket:1', REDIS_DRIVER,
         'unix:///path/to/socket:1'),
        ('memcache:///tmp/memcached.sock',
         'django.core.cache.backends.memcached.MemcachedCache',
         'unix:/tmp/memcached.sock'),
        ('memcache://172.19.26.240:11211,172.19.26.242:11212',
         'django.core.cache.backends.memcached.MemcachedCache',
         ['172.19.26.240:11211', '172.19.26.242:11212']),
        ('memcache://127.0.0.1:11211',
         'django.core.cache.backends.memcached.MemcachedCache',
         '127.0.0.1:11211'),
        ('pymemcache://127.0.0.1:11211',
         PYMEMCACHE_DRIVER,
         '127.0.0.1:11211'),
        ('pymemcache://memcached:11211/?key_prefix=ci',
         PYMEMCACHE_DRIVER,
         'memcached:11211'),
    ],
    ids=[
        'dbcache',
        'filecache',
        'filecache_win',
        'locmemcache_empty',
        'locmemcache',
        'dummycache',
        'rediss',
        'redis_with_password',
        'redis_multiple',
        'redis_socket',
        'memcached_socket',
        'memcached_multiple',
        'memcached',
        'pylibmccache',
        'pylibmccache_trailing_slash',
    ],
)
def test_cache_parsing(url, backend, location):
    url = Env.cache_url_config(url)

    assert url['BACKEND'] == backend
    assert url['LOCATION'] == location


@pytest.mark.parametrize('django_version', ((3, 2), (3, 1)))
@pytest.mark.parametrize('pymemcache_installed', (True, False))
def test_pymemcache_compat(django_version, pymemcache_installed):
    old = 'django.core.cache.backends.memcached.PyLibMCCache'
    new = 'django.core.cache.backends.memcached.PyMemcacheCache'
    with mock.patch.object(django, 'VERSION', django_version):
        with mock.patch('environ.compat.find_spec') as mock_find_spec:
            mock_find_spec.return_value = pymemcache_installed
            driver = environ.compat.choose_pymemcache_driver()
            if django_version and django_version < (3, 2):
                assert driver == old
            else:
                assert driver == new if pymemcache_installed else old


@pytest.mark.parametrize('django_version', ((4, 0), (3, 2)))
@pytest.mark.parametrize('django_redis_installed', (True, False))
def test_rediscache_compat(django_version, django_redis_installed):
    django_new = 'django.core.cache.backends.redis.RedisCache'
    redis_cache = 'redis_cache.RedisCache'
    django_redis = 'django_redis.cache.RedisCache'

    with mock.patch.object(django, 'VERSION', django_version):
        with mock.patch('environ.compat.find_spec') as mock_find_spec:
            mock_find_spec.return_value = django_redis_installed
            driver = environ.compat.choose_rediscache_driver()
            if django_redis_installed:
                assert driver == django_redis
            elif django_version and django_version >= (4, 0):
                assert driver == django_new
            else:
                assert driver == redis_cache



@pytest.mark.parametrize('django_valkey_installed', (True, False))
def test_valkey_compat(django_valkey_installed):
    with mock.patch('environ.compat.find_spec') as mock_find_spec:
        mock_find_spec.return_value = django_valkey_installed
        driver = environ.compat.choose_valkey_driver()
        redis_driver = environ.compat.choose_rediscache_driver()

    if django_valkey_installed:
        assert driver == 'django_valkey.cache.ValkeyCache'
    else:
        assert driver == redis_driver


VALKEY_DRIVER_SCHEMES = [
    ('django_valkey.cache.ValkeyCache', 'valkey', 'TIMEOUT', 'CLIENT_CLASS'),
    ('django.core.cache.backends.redis.RedisCache', 'redis', 'timeout',
     'client_class'),
    ('django_redis.cache.RedisCache', 'redis', 'TIMEOUT', 'CLIENT_CLASS'),
]
VALKEY_DRIVER_IDS = ['django_valkey', 'django', 'django_redis']


@pytest.mark.parametrize(
    'url,location',
    [
        ('valkey://127.0.0.1:6379/1', '{scheme}://127.0.0.1:6379/1'),
        ('valkeys://127.0.0.1:6379/1', '{scheme}s://127.0.0.1:6379/1'),
        ('valkey://:valkeypass@127.0.0.1:6379/0',
         '{scheme}://:valkeypass@127.0.0.1:6379/0'),
        ('valkey://host1:6379,host2:6379,host3:9999/1',
         ['{scheme}://host1:6379/1', '{scheme}://host2:6379/1',
          '{scheme}://host3:9999/1']),
        ('valkey:///path/to/socket:1', 'unix:///path/to/socket:1'),
    ],
    ids=['valkey', 'valkeys', 'valkey_with_password', 'valkey_multiple',
         'valkey_socket'],
)
@pytest.mark.parametrize('valkey_driver,scheme,timeout_key,client_class_key',
                         VALKEY_DRIVER_SCHEMES, ids=VALKEY_DRIVER_IDS)
def test_valkey_parsing(url, location, valkey_driver, scheme, timeout_key,
                        client_class_key):
    mocked_cache_schemes = Env.CACHE_SCHEMES.copy()
    mocked_cache_schemes.update({
        'valkey': valkey_driver,
        'valkeys': valkey_driver,
    })
    with mock.patch.object(Env, 'CACHE_SCHEMES', mocked_cache_schemes):
        config = Env.cache_url_config(url)

    if isinstance(location, list):
        location = [loc.format(scheme=scheme) for loc in location]
    else:
        location = location.format(scheme=scheme)
    assert config['BACKEND'] == valkey_driver
    assert config['LOCATION'] == location


@pytest.mark.parametrize('valkey_driver,scheme,timeout_key,client_class_key',
                         VALKEY_DRIVER_SCHEMES, ids=VALKEY_DRIVER_IDS)
def test_valkey_options_parsing(valkey_driver, scheme, timeout_key,
                                client_class_key):
    mocked_cache_schemes = Env.CACHE_SCHEMES.copy()
    mocked_cache_schemes.update({
        'valkey': valkey_driver,
        'valkeys': valkey_driver,
    })
    with mock.patch.object(Env, 'CACHE_SCHEMES', mocked_cache_schemes):
        config = Env.cache_url_config(
            'valkey://127.0.0.1:6379/1?timeout=None&client_class=foo.Client')

    assert config[timeout_key] is None
    assert config['OPTIONS'] == {client_class_key: 'foo.Client'}


@pytest.mark.parametrize(
    'url,backend,location',
    [
        ('valkey://127.0.0.1:6379/1', 'django_valkey.cache.ValkeyCache',
         'valkey://127.0.0.1:6379/1'),
        ('valkey://127.0.0.1:6379/1',
         'django.core.cache.backends.redis.RedisCache',
         'redis://127.0.0.1:6379/1'),
        ('redis://127.0.0.1:6379/1', 'django_valkey.cache.ValkeyCache',
         'redis://127.0.0.1:6379/1'),
    ],
    ids=['valkey_to_django_valkey', 'valkey_to_django',
         'redis_to_django_valkey'],
)
def test_valkey_custom_backend(url, backend, location):
    config = Env.cache_url_config(url, backend=backend)

    assert config['BACKEND'] == backend
    assert config['LOCATION'] == location


@pytest.mark.parametrize('redis_driver,client_class_key,password_key',
    [
        ('django.core.cache.backends.redis.RedisCache', 'client_class', 'password'),
        ('django_redis.cache.RedisCache', 'CLIENT_CLASS', 'PASSWORD'),
    ],
    ids=[
        'django',
        'django_redis',
    ],
)
def test_redis_parsing(redis_driver, client_class_key, password_key):
    mocked_cache_schemes = Env.CACHE_SCHEMES.copy()
    mocked_cache_schemes.update({
        'rediscache': redis_driver,
        'redis': redis_driver,
        'rediss': redis_driver,
    })
    with mock.patch.object(Env, 'CACHE_SCHEMES', mocked_cache_schemes):
        url = ('rediscache://127.0.0.1:6379/1?client_class='
               'django_redis.client.DefaultClient&password=secret')
        url = Env.cache_url_config(url)

        assert url['BACKEND'] == redis_driver
        assert url['LOCATION'] == 'redis://127.0.0.1:6379/1'
        assert url['OPTIONS'] == {
            client_class_key: 'django_redis.client.DefaultClient',
            password_key: 'secret',
        }


@pytest.mark.parametrize('redis_driver,client_class_key',
    [
        ('django.core.cache.backends.redis.RedisCache', 'client_class'),
        ('django_redis.cache.RedisCache', 'CLIENT_CLASS'),
    ],
    ids=[
        'django',
        'django_redis',
    ],
)
def test_redis_socket_url(redis_driver, client_class_key):
    mocked_cache_schemes = Env.CACHE_SCHEMES.copy()
    mocked_cache_schemes.update({
        'rediscache': redis_driver,
        'redis': redis_driver,
        'rediss': redis_driver,
    })
    with mock.patch.object(Env, 'CACHE_SCHEMES', mocked_cache_schemes):
        url = ('redis://:redispass@/path/to/socket.sock?db=0'
               '&client_class=django_redis.client.DefaultClient')
        url = Env.cache_url_config(url)

        assert url['BACKEND'] == redis_driver
        assert url['LOCATION'] == 'unix://:redispass@/path/to/socket.sock?db=0'
        assert url['OPTIONS'] == {
            client_class_key: 'django_redis.client.DefaultClient'
        }


def test_options_parsing():
    url = 'filecache:///var/tmp/django_cache?timeout=60&max_entries=1000&cull_frequency=0'
    url = Env.cache_url_config(url)

    assert url['BACKEND'] == 'django.core.cache.backends.filebased.FileBasedCache'
    assert url['LOCATION'] == '/var/tmp/django_cache'
    assert url['TIMEOUT'] == 60
    assert url['OPTIONS'] == {
        'MAX_ENTRIES': 1000,
        'CULL_FREQUENCY': 0,
    }


def test_custom_backend():
    url = 'memcache://127.0.0.1:5400?foo=option&bars=9001'
    backend = 'django_redis.cache.RedisCache'
    url = Env.cache_url_config(url, backend)

    assert url['BACKEND'] == backend
    assert url['LOCATION'] == '127.0.0.1:5400'
    assert url['OPTIONS'] == {
        'FOO': 'option',
        'BARS': 9001,
    }


def test_unknown_backend():
    url = 'unknown-scheme://127.0.0.1:1000'
    with pytest.raises(ImproperlyConfigured) as excinfo:
        Env.cache_url_config(url)
    assert str(excinfo.value) == 'Invalid cache schema unknown-scheme'


def test_empty_url_is_mapped_to_empty_config():
    assert Env.cache_url_config('') == {}
    assert Env.cache_url_config(None) == {}


@pytest.mark.parametrize(
    'chars',
    ['!', '$', '&', "'", '(', ')', '*', '+', ';', '=', '-', '.', '-v1.2']
)
def test_cache_url_password_using_sub_delims(monkeypatch, chars):
    """Ensure CACHE_URL passwords may contains some unsafe characters.

    See: https://github.com/joke2k/django-environ/issues/200 for details."""
    url = 'rediss://enigma:secret{}@ondigitalocean.com:25061/2'.format(chars)
    monkeypatch.setenv('CACHE_URL', url)
    env = Env()

    result = env.cache()
    assert result['BACKEND'] == REDIS_DRIVER
    assert result['LOCATION'] == url

    result = env.cache_url_config(url)
    assert result['BACKEND'] == REDIS_DRIVER
    assert result['LOCATION'] == url

    url = 'rediss://enigma:sec{}ret@ondigitalocean.com:25061/2'.format(chars)
    monkeypatch.setenv('CACHE_URL', url)
    env = Env()

    result = env.cache()
    assert result['BACKEND'] == REDIS_DRIVER
    assert result['LOCATION'] == url

    result = env.cache_url_config(url)
    assert result['BACKEND'] == REDIS_DRIVER
    assert result['LOCATION'] == url

    url = 'rediss://enigma:{}secret@ondigitalocean.com:25061/2'.format(chars)
    monkeypatch.setenv('CACHE_URL', url)
    env = Env()

    result = env.cache()
    assert result['BACKEND'] == REDIS_DRIVER
    assert result['LOCATION'] == url

    result = env.cache_url_config(url)
    assert result['BACKEND'] == REDIS_DRIVER
    assert result['LOCATION'] == url


@pytest.mark.parametrize(
    'chars', ['%3A', '%2F', '%3F', '%23', '%5B', '%5D', '%40', '%2C']
)
def test_cache_url_password_using_gen_delims(monkeypatch, chars):
    """Ensure CACHE_URL passwords may contains %-encoded characters.

    See: https://github.com/joke2k/django-environ/issues/200 for details."""
    url = 'rediss://enigma:secret{}@ondigitalocean.com:25061/2'.format(chars)
    monkeypatch.setenv('CACHE_URL', url)
    env = Env()

    result = env.cache()
    assert result['BACKEND'] == REDIS_DRIVER
    assert result['LOCATION'] == url

    url = 'rediss://enigma:sec{}ret@ondigitalocean.com:25061/2'.format(chars)
    monkeypatch.setenv('CACHE_URL', url)
    env = Env()

    result = env.cache()
    assert result['BACKEND'] == REDIS_DRIVER
    assert result['LOCATION'] == url

    url = 'rediss://enigma:{}secret@ondigitalocean.com:25061/2'.format(chars)
    monkeypatch.setenv('CACHE_URL', url)
    env = Env()

    result = env.cache()
    assert result['BACKEND'] == REDIS_DRIVER
    assert result['LOCATION'] == url


def test_cache_url_env_using_default():
    env = Env(CACHE_URL=(str, "locmemcache://"))
    result = env.cache()

    assert result["BACKEND"] == "django.core.cache.backends.locmem.LocMemCache"
    assert result["LOCATION"] == ""
