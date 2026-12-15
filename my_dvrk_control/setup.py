from setuptools import find_packages, setup

package_name = 'my_dvrk_control'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='radithya',
    maintainer_email='alhamdikaradit@gmail.com',
    description='TODO: Package description',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'psm_test = my_dvrk_control.psm_test:main',
            'psm_keyboard = my_dvrk_control.psm_keyboard:main',
            'psm_keyboard_cp = my_dvrk_control.psm_keyboard_cp:main',
            'psm_gamepad = my_dvrk_control.psm_gamepad:main',
            'keyboard_dvrk = my_dvrk_control.keyboard_dvrk:main',
            'dvrk_controller = my_dvrk_control.dvrk_controller:main',
        ],
    },
)
