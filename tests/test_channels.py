# This file is part of the django-environ.
#
# Copyright (c) 2024-present, Daniele Faraglia <daniele.faraglia@gmail.com>
# Copyright (c) 2021-2024, Serghei Iakovlev <oss@serghei.pl>
# Copyright (c) 2013-2021, Daniele Faraglia <daniele.faraglia@gmail.com>
#
# For the full copyright and license information, please view
# the LICENSE.txt file that was distributed with this source code.

from unittest import mock

from environ import Env
import environ.compat
import pytest
from django.core.exceptions import ImproperlyConfigured


def test_channels_parsing():
    url = "inmemory://"
    result = Env.channels_url_config(url)
    assert result["BACKEND"] == "channels.layers.InMemoryChannelLayer"

    url = "redis://user:password@localhost:6379/0"
    result = Env.channels_url_config(url)
    assert result["BACKEND"] == "channels_redis.core.RedisChannelLayer"
    assert result["CONFIG"]["hosts"][0] == "redis://user:password@localhost:6379/0"

    url = "rediss://user:password@localhost:6379/0"
    result = Env.channels_url_config(url)
    assert result["BACKEND"] == "channels_redis.core.RedisChannelLayer"
    assert result["CONFIG"]["hosts"][0] == "rediss://user:password@localhost:6379/0"

    url = "redis+pubsub://user:password@localhost:6379/0"
    result = Env.channels_url_config(url)
    assert result["BACKEND"] == "channels_redis.pubsub.RedisPubSubChannelLayer"
    assert result["CONFIG"]["hosts"][0] == "redis://user:password@localhost:6379/0"

    url = "rediss+pubsub://user:password@localhost:6379/0"
    result = Env.channels_url_config(url)
    assert result["BACKEND"] == "channels_redis.pubsub.RedisPubSubChannelLayer"
    assert result["CONFIG"]["hosts"][0] == "rediss://user:password@localhost:6379/0"


@pytest.mark.parametrize('channels_valkey_installed', (True, False))
def test_valkey_channels_compat(channels_valkey_installed):
    with mock.patch('environ.compat.find_spec') as mock_find_spec:
        mock_find_spec.return_value = channels_valkey_installed
        drivers = environ.compat.choose_valkey_channels_drivers()

    if channels_valkey_installed:
        assert drivers == (
            'channels_valkey.core.ValkeyChannelLayer',
            'channels_valkey.pubsub.ValkeyPubSubChannelLayer',
        )
    else:
        assert drivers == (
            'channels_redis.core.RedisChannelLayer',
            'channels_redis.pubsub.RedisPubSubChannelLayer',
        )


@pytest.mark.parametrize(
    'url,host',
    [
        ('valkey://user:password@localhost:6379/0',
         '{scheme}://user:password@localhost:6379/0'),
        ('valkeys://user:password@localhost:6379/0',
         '{scheme}s://user:password@localhost:6379/0'),
        ('valkey+pubsub://user:password@localhost:6379/0',
         '{scheme}://user:password@localhost:6379/0'),
        ('valkeys+pubsub://user:password@localhost:6379/0',
         '{scheme}s://user:password@localhost:6379/0'),
    ],
    ids=['valkey', 'valkeys', 'valkey_pubsub', 'valkeys_pubsub'],
)
@pytest.mark.parametrize(
    'core_driver,pubsub_driver,scheme',
    [
        ('channels_valkey.core.ValkeyChannelLayer',
         'channels_valkey.pubsub.ValkeyPubSubChannelLayer', 'valkey'),
        ('channels_redis.core.RedisChannelLayer',
         'channels_redis.pubsub.RedisPubSubChannelLayer', 'redis'),
    ],
    ids=['channels_valkey', 'channels_redis'],
)
def test_valkey_channels_parsing(url, host, core_driver, pubsub_driver,
                                 scheme):
    mocked_channels_schemes = Env.CHANNELS_SCHEMES.copy()
    mocked_channels_schemes.update({
        'valkey': core_driver,
        'valkeys': core_driver,
        'valkey+pubsub': pubsub_driver,
        'valkeys+pubsub': pubsub_driver,
    })
    with mock.patch.object(Env, 'CHANNELS_SCHEMES', mocked_channels_schemes):
        result = Env.channels_url_config(url)

    expected = pubsub_driver if '+pubsub' in url else core_driver
    assert result['BACKEND'] == expected
    assert result['CONFIG']['hosts'] == [host.format(scheme=scheme)]


def test_channels_backend_override():
    result = Env.channels_url_config("unsupported://", backend="custom.backend")
    assert result["BACKEND"] == "custom.backend"


def test_channels_invalid_schema():
    with pytest.raises(ImproperlyConfigured) as exc:
        Env.channels_url_config("unsupported://")
    assert 'Invalid channels schema unsupported' == str(exc.value)
