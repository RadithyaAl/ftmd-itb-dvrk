cmake_minimum_required (VERSION 3.16)
project (dvrk_config_itb VERSION 0.1.0)

find_package (ament_cmake QUIET)
if (ament_cmake_FOUND)
  ament_package ()
endif ()

install (
  DIRECTORY itb-dVRK
  DESTINATION share
  )
